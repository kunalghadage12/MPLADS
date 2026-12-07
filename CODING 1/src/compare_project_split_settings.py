
from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.ensemble import IsolationForest
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import confusion_matrix

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw"

FEATURES = [
    "quoted_cost_inr",
    "duration_days",
    "technical_score_0_100",
    "cost_vs_history_pct",
]

CONTAMINATION_SETTINGS = [0.05, 0.08, 0.10, 0.15]


def prepare_features(data, fill_values=None):
    X = data[FEATURES].copy()

    X["quoted_cost_inr"] = np.log1p(
        X["quoted_cost_inr"].clip(lower=0)
    )

    X = X.replace([np.inf, -np.inf], np.nan)

    if fill_values is None:
        fill_values = X.median()

    return X.fillna(fill_values), fill_values


def metrics(y_true, y_pred):
    tn, fp, fn, tp = confusion_matrix(
        y_true, y_pred, labels=[0, 1]
    ).ravel()

    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0
    )

    return {
        "flagged": tp + fp,
        "detected": tp,
        "false_alarms": fp,
        "missed": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def main():
    proposals = pd.read_csv(DATA_DIR / "sample_proposals.csv")
    history = pd.read_csv(DATA_DIR / "historical_projects.csv")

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

    # Recreate the same 160-project development / 40-project test split.
    project_labels = proposals.groupby("project_id")[
        "synthetic_anomaly_label"
    ].max()

    rng = np.random.RandomState(42)
    development_projects = []
    test_projects = []

    for label in [0, 1]:
        ids = project_labels[project_labels == label].index.to_numpy()
        rng.shuffle(ids)
        n_test = round(len(ids) * 0.20)

        test_projects.extend(ids[:n_test])
        development_projects.extend(ids[n_test:])

    development = proposals[
        proposals["project_id"].isin(development_projects)
    ].copy()

    # Create one row per project for stratification.
    project_table = (
        development.groupby("project_id")[
            "synthetic_anomaly_label"
        ]
        .max()
        .reset_index()
        .rename(columns={"synthetic_anomaly_label": "project_has_anomaly"})
    )

    splitter = StratifiedKFold(
        n_splits=4,
        shuffle=True,
        random_state=123,
    )

    fold_results = []

    for fold, (train_idx, val_idx) in enumerate(
        splitter.split(
            project_table["project_id"],
            project_table["project_has_anomaly"],
        ),
        start=1,
    ):
        train_projects = set(
            project_table.iloc[train_idx]["project_id"]
        )
        val_projects = set(
            project_table.iloc[val_idx]["project_id"]
        )

        train_data = development[
            development["project_id"].isin(train_projects)
        ].copy()

        val_data = development[
            development["project_id"].isin(val_projects)
        ].copy()

        X_train, fill_values = prepare_features(train_data)
        X_val, _ = prepare_features(val_data, fill_values)

        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_val_scaled = scaler.transform(X_val)

        y_val = val_data["synthetic_anomaly_label"].astype(int).to_numpy()

        for contamination in CONTAMINATION_SETTINGS:
            model = IsolationForest(
                n_estimators=200,
                contamination=contamination,
                random_state=42,
            )
            model.fit(X_train_scaled)

            y_pred = (
                model.predict(X_val_scaled) == -1
            ).astype(int)

            row = metrics(y_val, y_pred)
            row["fold"] = fold
            row["contamination"] = contamination
            fold_results.append(row)

    results = pd.DataFrame(fold_results)

    summary = (
        results.groupby("contamination")[
            [
                "flagged", "detected", "false_alarms", "missed",
                "precision", "recall", "f1",
            ]
        ]
        .mean()
        .reset_index()
    )

    print("=== PROJECT-STRATIFIED VALIDATION ===")
    print("Dataset: Synthetic demonstration data")
    print("Development projects:", len(development_projects))
    print("Final test projects: untouched")
    print("Validation: 4 folds, stratified by project anomaly presence")
    print("Flags are review signals, not proof of fraud.\n")

    print(
        summary.to_string(
            index=False,
            formatters={
                "contamination": "{:.0%}".format,
                "flagged": "{:.1f}".format,
                "detected": "{:.1f}".format,
                "false_alarms": "{:.1f}".format,
                "missed": "{:.1f}".format,
                "precision": "{:.3f}".format,
                "recall": "{:.3f}".format,
                "f1": "{:.3f}".format,
            },
        )
    )


if __name__ == "__main__":
    main()
