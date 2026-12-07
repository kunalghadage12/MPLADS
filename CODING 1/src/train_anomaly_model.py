
"""Isolation Forest anomaly detection for the MPLADS research project.

The starter dataset is synthetic.
Flags are review signals, not proof of fraud.
"""

from pathlib import Path

import pandas as pd
import numpy as np
import joblib

from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw"
OUT_DIR = BASE_DIR / "data" / "processed"


def main():
    # Step 1: Load proposal and historical data
    proposals = pd.read_csv(DATA_DIR / "sample_proposals.csv")
    history = pd.read_csv(DATA_DIR / "historical_projects.csv")

    # Step 2: Calculate historical median cost by project category
    medians = history.groupby("project_category")[
        "actual_cost_inr"
    ].median()

    proposals["historical_median_cost_inr"] = (
        proposals["project_category"].map(medians)
    )

    # Step 3: Calculate percentage difference from historical cost
    proposals["cost_vs_history_pct"] = (
        (
            proposals["quoted_cost_inr"]
            - proposals["historical_median_cost_inr"]
        )
        / proposals["historical_median_cost_inr"]
    ) * 100

    # Step 4: Select features used by the ML model
    features = [
        "quoted_cost_inr",
        "duration_days",
        "technical_score_0_100",
        "cost_vs_history_pct",
    ]

    X = proposals[features].copy()

    # Reduce the effect of very large cost values
    X["quoted_cost_inr"] = np.log1p(
        X["quoted_cost_inr"].clip(lower=0)
    )

    # Handle any missing or infinite feature values safely
    X = X.replace([np.inf, -np.inf], np.nan)
    X = X.fillna(X.median())

    # Step 5: Standardize the features
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Step 6: Train the Isolation Forest model
    # 5% performed best by F1-score in our synthetic-data comparison.
    # It is a testing setting, not an estimate of real fraud prevalence.
    model = IsolationForest(
        n_estimators=200,
        contamination=0.05,
        random_state=42,
    )

    model.fit(X_scaled)

    # Step 7: Save the trained model, scaler, and feature names
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    model_path = OUT_DIR / "isolation_forest_model.joblib"

    joblib.dump(
        {
            "model": model,
            "scaler": scaler,
            "features": features,
        },
        model_path,
    )

    # Step 8: Detect unusual proposals
    predictions = model.predict(X_scaled)
    decision_scores = model.decision_function(X_scaled)

    # Step 9: Prepare the results
    result = proposals[
        [
            "proposal_id",
            "project_id",
            "company_name",
            "project_category",
            "quoted_cost_inr",
            "duration_days",
            "technical_score_0_100",
            "historical_median_cost_inr",
            "cost_vs_history_pct",
        ]
    ].copy()

    result["isolation_forest_flag"] = [
        "Review" if prediction == -1 else "No anomaly flagged"
        for prediction in predictions
    ]

    # Higher scores indicate more unusual records, not fraud probability
    result["anomaly_score"] = -decision_scores

    # Step 10: Save anomaly results
    results_path = OUT_DIR / "ml_anomaly_results.csv"

    result.sort_values(
        "anomaly_score",
        ascending=False,
    ).to_csv(results_path, index=False)

    # Step 11: Display the summary
    flagged_count = (predictions == -1).sum()

    print("=== ISOLATION FOREST: ML TRAINING ===")
    print(f"Records processed: {len(result)}")
    print("Dataset: Synthetic demonstration data")
    print("Training type: Unsupervised anomaly detection")
    print("Contamination setting: 5%")
    print(f"Proposals flagged for review: {flagged_count}")
    print("Flags are not proof of fraud.")
    print(f"Trained model saved to: {model_path}")
    print(f"ML results saved to: {results_path}")

    print("\n=== MOST UNUSUAL RECORDS (REVIEW CANDIDATES) ===")

    print(
        result.sort_values(
            "anomaly_score",
            ascending=False,
        )[
            [
                "proposal_id",
                "project_id",
                "company_name",
                "cost_vs_history_pct",
                "isolation_forest_flag",
                "anomaly_score",
            ]
        ].head(20).to_string(index=False)
    )


if __name__ == "__main__":
    main()
