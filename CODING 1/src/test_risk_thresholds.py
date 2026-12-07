"""Test risk-score thresholds on synthetic MPLADS data.

This is an experiment, not a validated fraud-detection system.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import precision_score, recall_score, f1_score

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw"
OUT_DIR = BASE_DIR / "data" / "processed"

PROPOSALS_PATH = DATA_DIR / "sample_proposals.csv"
REPORT_PATH = OUT_DIR / "combined_risk_report.csv"


def main():
    proposals = pd.read_csv(PROPOSALS_PATH)
    report = pd.read_csv(REPORT_PATH)

    df = proposals[
        ["proposal_id", "synthetic_anomaly_label"]
    ].merge(
        report[
            [
                "proposal_id",
                "cost_difference_pct",
                "duplicate_candidate",
                "anomaly_score",
                "eligible",
            ]
        ],
        on="proposal_id",
        how="inner",
        validate="one_to_one",
    )

    if len(df) != len(proposals):
        raise ValueError(
            "Proposal counts do not match. Check proposal IDs."
        )

    labels = pd.to_numeric(
        df["synthetic_anomaly_label"], errors="raise"
    ).astype(int)

    cost_deviation = pd.to_numeric(
        df["cost_difference_pct"], errors="coerce"
    ).abs().fillna(0)

    duplicate = (
        df["duplicate_candidate"]
        .astype(str).str.lower()
        .map({"true": True, "false": False})
        .fillna(False)
    )

    anomaly_score = pd.to_numeric(
        df["anomaly_score"], errors="coerce"
    )

    # Normalize the ML score using the observed dataset range.
    # This is a relative experimental score, not a probability.
    score_min = anomaly_score.min()
    score_max = anomaly_score.max()

    if pd.isna(score_min) or pd.isna(score_max):
        raise ValueError("Anomaly scores are missing.")

    if score_max == score_min:
        ml_score = pd.Series(0.0, index=df.index)
    else:
        ml_score = (
            (anomaly_score - score_min) / (score_max - score_min)
        ).clip(0, 1).fillna(0)

    # Cost deviation is capped at 100% for this experiment.
    cost_score = (cost_deviation / 100).clip(0, 1)

    # Experimental weights. These are not trained weights.
    risk_score = (
        0.50 * ml_score
        + 0.35 * cost_score
        + 0.15 * duplicate.astype(float)
    )

    print("=== RISK THRESHOLD EXPERIMENT ===")
    print("Dataset: synthetic demonstration data")
    print("Scores are experimental, not fraud probabilities.")
    print("Compliance failures are kept separate from anomaly scoring.")

    results = []

    for threshold in [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40]:
        predicted = (risk_score >= threshold).astype(int)

        tp = int(((predicted == 1) & (labels == 1)).sum())
        fp = int(((predicted == 1) & (labels == 0)).sum())
        fn = int(((predicted == 0) & (labels == 1)).sum())

        results.append({
            "threshold": threshold,
            "flagged": int(predicted.sum()),
            "detected": tp,
            "false_alarms": fp,
            "missed": fn,
            "precision": precision_score(
                labels, predicted, zero_division=0
            ),
            "recall": recall_score(
                labels, predicted, zero_division=0
            ),
            "f1": f1_score(
                labels, predicted, zero_division=0
            ),
        })

    result_df = pd.DataFrame(results)

    print("\nThreshold | Flagged | Detected | False alarms | Missed | Precision | Recall | F1")
    print("-" * 89)

    for _, row in result_df.iterrows():
        print(
            f"{row['threshold']:9.2f} | "
            f"{int(row['flagged']):7d} | "
            f"{int(row['detected']):8d} | "
            f"{int(row['false_alarms']):12d} | "
            f"{int(row['missed']):6d} | "
            f"{row['precision']:9.3f} | "
            f"{row['recall']:6.3f} | "
            f"{row['f1']:.3f}"
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUT_DIR / "risk_threshold_comparison.csv"
    result_df.to_csv(output_path, index=False)

    print(f"\nResults saved to: {output_path}")
    print(
        "\nImportant: these thresholds are tested on the same "
        "synthetic dataset used for development. They need "
        "independent validation before real-world use."
    )


if __name__ == "__main__":
    main()
