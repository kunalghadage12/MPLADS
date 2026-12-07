
from pathlib import Path

import pandas as pd
from sklearn.metrics import precision_score, recall_score, f1_score

from ai_engine import (
    load_data,
    detect_duplicates,
    detect_cost_anomalies,
    rank_proposals,
)
from combined_risk_engine import (
    detect_ml_anomalies,
    detect_same_project_cost,
)

BASE_DIR = Path(__file__).resolve().parents[1]


def to_bool(series):
    return (
        series.astype(str)
        .str.strip()
        .str.lower()
        .isin(["true", "1", "yes"])
    )


def evaluate_threshold(proposals, history, threshold):
    duplicates = detect_duplicates(proposals)
    costs = detect_cost_anomalies(
        proposals, history, tolerance=threshold
    )
    rankings = rank_proposals(proposals, history)
    same_project = detect_same_project_cost(proposals)
    ml = detect_ml_anomalies(proposals, history)

    duplicate_ids = set()
    if not duplicates.empty:
        duplicate_ids.update(duplicates["proposal_id"].astype(str))
        duplicate_ids.update(
            duplicates["matched_proposal_id"].astype(str)
        )

    report = proposals[["proposal_id"]].copy()
    report["duplicate_candidate"] = (
        report["proposal_id"].astype(str).isin(duplicate_ids)
    )

    report = report.merge(
        costs[["proposal_id", "cost_anomaly"]],
        on="proposal_id",
        validate="one_to_one",
    )
    report = report.merge(
        same_project[["proposal_id", "same_project_cost_flag"]],
        on="proposal_id",
        validate="one_to_one",
    )
    report = report.merge(
        ml[["proposal_id", "isolation_forest_flag"]],
        on="proposal_id",
        validate="one_to_one",
    )
    report = report.merge(
        rankings[["proposal_id", "eligible"]],
        on="proposal_id",
        validate="one_to_one",
    )

    report["ml_anomaly"] = report[
        "isolation_forest_flag"
    ].eq("Review")

    report["review_required"] = (
        report["duplicate_candidate"].astype(bool)
        | report["cost_anomaly"].astype(bool)
        | report["same_project_cost_flag"].astype(bool)
        | report["ml_anomaly"]
        | ~report["eligible"].fillna(False).astype(bool)
    )

    evaluated = proposals[
        ["proposal_id", "synthetic_anomaly_label"]
    ].merge(
        report[["proposal_id", "review_required"]],
        on="proposal_id",
        validate="one_to_one",
    )

    y_true = evaluated["synthetic_anomaly_label"].astype(int)
    y_pred = evaluated["review_required"].astype(int)

    tp = int(((y_true == 1) & (y_pred == 1)).sum())
    fp = int(((y_true == 0) & (y_pred == 1)).sum())
    fn = int(((y_true == 1) & (y_pred == 0)).sum())

    return {
        "threshold": f"{threshold:.0%}",
        "flagged": int(y_pred.sum()),
        "detected": tp,
        "false_alarms": fp,
        "missed": fn,
        "precision": precision_score(
            y_true, y_pred, zero_division=0
        ),
        "recall": recall_score(
            y_true, y_pred, zero_division=0
        ),
        "f1": f1_score(
            y_true, y_pred, zero_division=0
        ),
    }


def main():
    proposals, history = load_data()

    print("=== COMBINED ENGINE THRESHOLD EXPERIMENT ===")
    print("Synthetic demonstration data only.")
    print("Existing combined report will not be overwritten.")
    print("ML model and other checks remain unchanged.\n")

    results = [
        evaluate_threshold(proposals, history, threshold)
        for threshold in [0.30, 0.40, 0.50]
    ]

    table = pd.DataFrame(results)

    print(table.to_string(
        index=False,
        formatters={
            "precision": "{:.3f}".format,
            "recall": "{:.3f}".format,
            "f1": "{:.3f}".format,
        },
    ))

    output_path = (
        BASE_DIR / "data" / "processed"
        / "combined_threshold_experiment.csv"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(output_path, index=False)

    print(f"\nExperiment saved to: {output_path}")
    print("Synthetic labels are not verified fraud labels.")


if __name__ == "__main__":
    main()
