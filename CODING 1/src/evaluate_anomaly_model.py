
"""Evaluate the anomaly model against synthetic demo labels.

These results measure detection of planted synthetic anomalies,
not real-world fraud detection accuracy.
"""

from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    confusion_matrix,
    classification_report,
)

BASE_DIR = Path(__file__).resolve().parents[1]

DATA_PATH = (
    BASE_DIR / "data" / "processed" / "ml_anomaly_results.csv"
)
LABEL_PATH = (
    BASE_DIR / "data" / "raw" / "sample_proposals.csv"
)


def main():
    results = pd.read_csv(DATA_PATH)
    labels = pd.read_csv(LABEL_PATH)

    # Join model predictions to synthetic labels by proposal ID.
    df = labels[
        ["proposal_id", "synthetic_anomaly_label"]
    ].merge(
        results[
            ["proposal_id", "isolation_forest_flag"]
        ],
        on="proposal_id",
        how="inner",
        validate="one_to_one",
    )

    if len(df) != len(labels):
        raise ValueError(
            "Some proposals could not be matched to model results."
        )

    y_true = df["synthetic_anomaly_label"].astype(int)

    y_pred = (
        df["isolation_forest_flag"]
        .eq("Review")
        .astype(int)
    )

    print("=== SYNTHETIC ANOMALY MODEL EVALUATION ===")
    print(f"Records evaluated: {len(df)}")
    print(f"Known planted anomalies: {y_true.sum()}")
    print(f"Records flagged by model: {y_pred.sum()}")

    # Show actual labels against the AI's predictions.
    print("\n=== ANOMALY LABEL BREAKDOWN ===")
    print(
        pd.crosstab(
            df["synthetic_anomaly_label"],
            df["isolation_forest_flag"],
            rownames=["Actual synthetic label"],
            colnames=["AI prediction"],
        )
    )

    print("\nConfusion matrix:")
    print("Rows = actual labels (0, 1)")
    print("Columns = model predictions (0, 1)")
    print(
        confusion_matrix(
            y_true,
            y_pred,
            labels=[0, 1],
        )
    )

    print("\nClassification report:")
    print(
        classification_report(
            y_true,
            y_pred,
            labels=[0, 1],
            target_names=["Normal", "Synthetic anomaly"],
            zero_division=0,
        )
    )

    print(
        "\nNote: These metrics evaluate synthetic labels only. "
        "They do not establish real-world fraud detection accuracy."
    )


if __name__ == "__main__":
    main()
