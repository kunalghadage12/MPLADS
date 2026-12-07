
"""Evaluate the combined MPLADS review engine.

The dataset contains planted synthetic anomalies, not verified
real-world fraud labels. Results are for prototype evaluation only.
"""

from pathlib import Path

import pandas as pd
from sklearn.metrics import confusion_matrix, classification_report

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw"
OUT_DIR = BASE_DIR / "data" / "processed"

PROPOSALS_PATH = DATA_DIR / "sample_proposals.csv"
REPORT_PATH = OUT_DIR / "combined_risk_report.csv"


def to_bool(series, column_name):
    """Safely convert CSV Boolean values to True/False."""

    if pd.api.types.is_bool_dtype(series):
        return series.fillna(False)

    values = series.astype(str).str.strip().str.lower()
    converted = values.map({
        "true": True,
        "false": False,
        "1": True,
        "0": False,
    })

    if converted.isna().any():
        unexpected = values[converted.isna()].unique().tolist()
        raise ValueError(
            f"Unexpected values in {column_name}: {unexpected}"
        )

    return converted.astype(bool)


def evaluate_predictions(title, y_true, y_pred):
    """Print evaluation metrics for one set of predictions."""

    tn, fp, fn, tp = confusion_matrix(
        y_true, y_pred, labels=[0, 1]
    ).ravel()

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall)
        else 0.0
    )

    print(f"\n=== {title} ===")
    print(f"Proposals flagged: {int(y_pred.sum())}")
    print(f"Correctly detected planted anomalies: {tp}")
    print(f"Normal proposals flagged (false alarms): {fp}")
    print(f"Planted anomalies missed: {fn}")
    print(f"Normal proposals not flagged: {tn}")
    print(f"Precision: {precision:.3f}")
    print(f"Recall:    {recall:.3f}")
    print(f"F1-score:  {f1:.3f}")

    return {
        "method": title,
        "flagged": int(y_pred.sum()),
        "true_positives": int(tp),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_negatives": int(tn),
        "precision": precision,
        "recall": recall,
        "f1_score": f1,
    }


def main():
    proposals = pd.read_csv(PROPOSALS_PATH)
    report = pd.read_csv(REPORT_PATH)

    required_source_columns = {
        "proposal_id",
        "synthetic_anomaly_label",
    }

    required_report_columns = {
        "proposal_id",
        "review_required",
        "duplicate_candidate",
        "cost_anomaly",
        "ml_anomaly",
        "eligible",
        "same_project_cost_flag",
    }

    missing_source = required_source_columns - set(proposals.columns)
    missing_report = required_report_columns - set(report.columns)

    if missing_source:
        raise ValueError(
            f"Missing columns in source dataset: {sorted(missing_source)}"
        )

    if missing_report:
        raise ValueError(
            "The combined report is missing columns: "
            f"{sorted(missing_report)}. Run "
            "'python src/combined_risk_engine.py' first."
        )

    if proposals["proposal_id"].duplicated().any():
        raise ValueError("Duplicate proposal IDs in source dataset.")

    if report["proposal_id"].duplicated().any():
        raise ValueError("Duplicate proposal IDs in combined report.")

    evaluation = proposals[
        ["proposal_id", "synthetic_anomaly_label"]
    ].merge(
        report[list(required_report_columns)],
        on="proposal_id",
        how="inner",
        validate="one_to_one",
    )

    if len(evaluation) != len(proposals) or len(report) != len(proposals):
        raise ValueError(
            "Proposal counts do not match between source data "
            "and combined report."
        )

    y_true = pd.to_numeric(
        evaluation["synthetic_anomaly_label"],
        errors="raise",
    ).astype(int)

    if not y_true.isin([0, 1]).all():
        raise ValueError("Synthetic labels must contain only 0 and 1.")

    current_flags = to_bool(
        evaluation["review_required"], "review_required"
    )
    duplicate_flags = to_bool(
        evaluation["duplicate_candidate"], "duplicate_candidate"
    )
    historical_cost_flags = to_bool(
        evaluation["cost_anomaly"], "cost_anomaly"
    )
    ml_flags = to_bool(
        evaluation["ml_anomaly"], "ml_anomaly"
    )
    eligibility = to_bool(
        evaluation["eligible"], "eligible"
    )
    same_project_flags = to_bool(
        evaluation["same_project_cost_flag"],
        "same_project_cost_flag",
    )

    # Reconstruct the previous combined engine without the new rule.
    previous_engine_flags = (
        duplicate_flags
        | historical_cost_flags
        | ml_flags
        | ~eligibility
    )

    # The new rule's incremental contribution to the review queue.
    new_only_flags = same_project_flags & ~previous_engine_flags

    print("=== MPLADS SYNTHETIC EVALUATION ===")
    print("Dataset: synthetic demonstration data")
    print("Synthetic labels are not verified fraud labels.")
    print(f"Records evaluated: {len(evaluation)}")
    print(f"Planted synthetic anomalies: {int(y_true.sum())}")
    print(
        "Same-project cost flags: "
        f"{int(same_project_flags.sum())}"
    )
    print(
        "New proposals added by same-project check: "
        f"{int(new_only_flags.sum())}"
    )

    # Evaluate the reconstructed engine before adding the new rule.
    baseline_result = evaluate_predictions(
        "PREVIOUS COMBINED ENGINE (WITHOUT NEW RULE)",
        y_true,
        previous_engine_flags.astype(int),
    )

    # Evaluate the actual updated combined engine.
    updated_result = evaluate_predictions(
        "UPDATED COMBINED ENGINE",
        y_true,
        current_flags.astype(int),
    )

    # Evaluate the new rule on its own.
    same_project_result = evaluate_predictions(
        "SAME-PROJECT COST CHECK ALONE",
        y_true,
        same_project_flags.astype(int),
    )

    print("\n=== CHANGE AFTER INTEGRATION ===")
    print(
        "Change in proposals flagged: "
        f"{updated_result['flagged'] - baseline_result['flagged']:+d}"
    )
    print(
        "Change in detected planted anomalies: "
        f"{updated_result['true_positives'] - baseline_result['true_positives']:+d}"
    )
    print(
        "Change in false alarms: "
        f"{updated_result['false_positives'] - baseline_result['false_positives']:+d}"
    )
    print(
        "Change in missed planted anomalies: "
        f"{updated_result['false_negatives'] - baseline_result['false_negatives']:+d}"
    )

    print("\n=== UPDATED ENGINE CLASSIFICATION REPORT ===")
    print(
        classification_report(
            y_true,
            current_flags.astype(int),
            labels=[0, 1],
            target_names=["Normal", "Synthetic anomaly"],
            zero_division=0,
            digits=3,
        )
    )

    # Save a compact comparison report for later reference.
    comparison = pd.DataFrame([
        baseline_result,
        updated_result,
        same_project_result,
    ])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUT_DIR / "combined_engine_evaluation.csv"
    comparison.to_csv(output_path, index=False)

    print(f"Evaluation comparison saved to: {output_path}")
    print(
        "\nReminder: these results measure agreement with planted "
        "synthetic labels, not real-world fraud detection accuracy."
    )


if __name__ == "__main__":
    main()
