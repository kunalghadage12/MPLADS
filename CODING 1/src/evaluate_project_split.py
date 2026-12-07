
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import classification_report, confusion_matrix


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw"
OUT_DIR = BASE_DIR / "data" / "processed"


def main():
    # Step 1: Load the synthetic datasets
    proposals = pd.read_csv(DATA_DIR / "sample_proposals.csv")
    history = pd.read_csv(DATA_DIR / "historical_projects.csv")

    print("Dataset: Synthetic demonstration data")
    print("Labels are planted examples, not verified fraud.")

    # Step 2: Create historical cost features
    medians = history.groupby("project_category")[
        "actual_cost_inr"
    ].median()

    proposals["historical_median_cost_inr"] = (
        proposals["project_category"].map(medians)
    )

    proposals["cost_vs_history_pct"] = (
        (
            proposals["quoted_cost_inr"]
            - proposals["historical_median_cost_inr"]
        )
        / proposals["historical_median_cost_inr"]
    ) * 100

    features = [
        "quoted_cost_inr",
        "duration_days",
        "technical_score_0_100",
        "cost_vs_history_pct",
    ]

    # Step 3: Split by project, not by individual proposal
    project_labels = (
        proposals.groupby("project_id")["synthetic_anomaly_label"]
        .max()
    )

    rng = np.random.RandomState(42)
    development_projects = []
    test_projects = []

    # Stratify by whether a project contains a planted anomaly
    for label in [0, 1]:
        project_ids = project_labels[
            project_labels == label
        ].index.to_numpy()

        rng.shuffle(project_ids)

        n_test = round(len(project_ids) * 0.20)

        test_projects.extend(project_ids[:n_test])
        development_projects.extend(project_ids[n_test:])

    development = proposals[
        proposals["project_id"].isin(development_projects)
    ].copy()

    test = proposals[
        proposals["project_id"].isin(test_projects)
    ].copy()

    print("\n=== PROJECT-LEVEL SPLIT ===")
    print(f"Development projects: {len(development_projects)}")
    print(f"Test projects: {len(test_projects)}")
    print(f"Development proposals: {len(development)}")
    print(f"Test proposals: {len(test)}")

    # Step 4: Prepare features separately
    def prepare_features(data):
        X = data[features].copy()

        X["quoted_cost_inr"] = np.log1p(
            X["quoted_cost_inr"].clip(lower=0)
        )

        X = X.replace([np.inf, -np.inf], np.nan)
        return X

    X_development = prepare_features(development)
    X_test = prepare_features(test)

    # Learn missing-value replacements from development data only
    fill_values = X_development.median()

    X_development = X_development.fillna(fill_values)
    X_test = X_test.fillna(fill_values)

    # Learn scaling from development data only
    scaler = StandardScaler()

    X_development_scaled = scaler.fit_transform(X_development)
    X_test_scaled = scaler.transform(X_test)

    # Step 5: Train a temporary model
    model = IsolationForest(
        n_estimators=200,
        contamination=0.05,
        random_state=42,
    )

    model.fit(X_development_scaled)

    # Step 6: Evaluate on unseen projects
    predictions = model.predict(X_test_scaled)

    y_true = test["synthetic_anomaly_label"].astype(int).to_numpy()
    y_pred = (predictions == -1).astype(int)

    print("\n=== UNSEEN PROJECT EVALUATION ===")
    print("Contamination setting: 5%")
    print(f"Test proposals flagged: {int(y_pred.sum())} / {len(test)}")
    print(f"Planted anomalies in test: {int(y_true.sum())}")

    print("\nConfusion matrix:")
    print("Rows = actual [normal, anomaly]")
    print("Columns = predicted [normal, anomaly]")
    print(confusion_matrix(y_true, y_pred, labels=[0, 1]))

    print("\nClassification report:")
    print(
        classification_report(
            y_true,
            y_pred,
            labels=[0, 1],
            target_names=["Normal", "Synthetic anomaly"],
            zero_division=0,
            digits=3,
        )
    )

    # Save test predictions separately
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    results = test[
        ["proposal_id", "project_id", "company_name",
         "synthetic_anomaly_label"]
    ].copy()

    results["predicted_anomaly"] = y_pred
    results["anomaly_score"] = -model.decision_function(
        X_test_scaled
    )

    output_path = OUT_DIR / "project_split_evaluation.csv"
    results.sort_values(
        "anomaly_score", ascending=False
    ).to_csv(output_path, index=False)

    print(f"Test predictions saved to: {output_path}")
    print("\nThe saved production model was not changed.")


if __name__ == "__main__":
    main()
