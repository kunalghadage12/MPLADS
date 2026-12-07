
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw"
OUT_DIR = BASE_DIR / "data" / "processed"

PROPOSALS_PATH = DATA_DIR / "sample_proposals.csv"
REPORT_PATH = OUT_DIR / "combined_risk_report.csv"


def to_bool(series):
    return (
        series.astype(str)
        .str.strip()
        .str.lower()
        .isin(["true", "1", "yes"])
    )


def main():
    proposals = pd.read_csv(PROPOSALS_PATH)
    report = pd.read_csv(REPORT_PATH)

    # Keep the original synthetic labels from the source dataset.
    labels = proposals[
        ["proposal_id", "synthetic_anomaly_label"]
    ].copy()

    labels["synthetic_anomaly_label"] = pd.to_numeric(
        labels["synthetic_anomaly_label"],
        errors="raise",
    ).astype(int)

    if labels["proposal_id"].duplicated().any():
        raise ValueError("Duplicate proposal IDs in source dataset.")

    if report["proposal_id"].duplicated().any():
        raise ValueError("Duplicate proposal IDs in combined report.")

    # Remove the label column from the report if it also exists there.
    report = report.drop(
        columns=["synthetic_anomaly_label"],
        errors="ignore",
    )

    data = labels.merge(
        report,
        on="proposal_id",
        how="inner",
        validate="one_to_one",
    )

    if len(data) != len(proposals):
        raise ValueError(
            "Proposal counts do not match. Rerun the combined engine."
        )

    if "review_required" not in data.columns:
        raise ValueError(
            "review_required column is missing from combined report."
        )

    # False alarms: normal synthetic records flagged for review.
    false_alarms = data[
        (data["synthetic_anomaly_label"] == 0)
        & to_bool(data["review_required"])
    ].copy()

    print("=== FALSE-ALARM ANALYSIS ===")
    print("Dataset: synthetic demonstration data")
    print(f"False alarms found: {len(false_alarms)}")

    checks = {
        "Duplicate detection": "duplicate_candidate",
        "Historical cost check": "cost_anomaly",
        "Isolation Forest": "ml_anomaly",
        "Same-project cost check": "same_project_cost_flag",
    }

    print("\n=== FALSE ALARMS BY CHECK ===")

    available_checks = []

    for name, column in checks.items():
        if column in data.columns:
            available_checks.append(column)

            count = int(
                (to_bool(false_alarms[column])).sum()
            )
            print(f"{name}: {count}")
        else:
            print(f"{name}: column not found ({column})")

    if "eligible" in data.columns:
        count = int((~to_bool(false_alarms["eligible"])).sum())
        print(f"Eligibility failure: {count}")

    # Count how many available checks flag each false alarm.
    if available_checks:
        false_alarms["number_of_flags"] = sum(
            to_bool(false_alarms[column]).astype(int)
            for column in available_checks
        )

        print("\n=== FALSE ALARMS WITH MOST FLAGS ===")

        display_columns = [
            column for column in [
                "proposal_id",
                "project_id",
                "company_name",
                "number_of_flags",
            ]
            if column in false_alarms.columns
        ]

        print(
            false_alarms.sort_values(
                "number_of_flags",
                ascending=False,
            )[display_columns].head(15).to_string(index=False)
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUT_DIR / "false_alarm_analysis.csv"
    false_alarms.to_csv(output_path, index=False)

    print(f"\nDetailed results saved to: {output_path}")
    print(
        "\nReminder: these are false alarms relative to synthetic "
        "labels, not verified real-world fraud cases."
    )


if __name__ == "__main__":
    main()
