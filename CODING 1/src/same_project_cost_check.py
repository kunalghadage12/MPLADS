"""Compare proposal costs against other bids for the same project.

Synthetic demonstration data only.
Flags indicate proposals for review, not proof of fraud.
"""

from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
PROPOSALS_PATH = BASE_DIR / "data" / "raw" / "sample_proposals.csv"
OUT_PATH = BASE_DIR / "data" / "processed" / "same_project_cost_flags.csv"

# Provisional threshold for initial testing.
DEVIATION_THRESHOLD_PCT = 30.0


def run():
    df = pd.read_csv(PROPOSALS_PATH)

    # Calculate the median quoted cost among bids for each project.
    df["project_bid_median_inr"] = (
        df.groupby("project_id")["quoted_cost_inr"]
        .transform("median")
    )

    # Calculate each quote's percentage difference from its project median.
    df["project_cost_difference_pct"] = (
        (
            df["quoted_cost_inr"] - df["project_bid_median_inr"]
        )
        / df["project_bid_median_inr"]
    ) * 100

    # Flag quotes whose absolute deviation exceeds the threshold.
    df["same_project_cost_flag"] = (
        df["project_cost_difference_pct"].abs()
        > DEVIATION_THRESHOLD_PCT
    )

    # Assign a simple risk description for flagged bids.
    df["same_project_cost_reason"] = ""

    high_mask = (
        df["same_project_cost_flag"]
        & (df["project_cost_difference_pct"] > 0)
    )

    low_mask = (
        df["same_project_cost_flag"]
        & (df["project_cost_difference_pct"] < 0)
    )

    df.loc[high_mask, "same_project_cost_reason"] = (
        "Quote is more than 30% above the median bid for this project"
    )

    df.loc[low_mask, "same_project_cost_reason"] = (
        "Quote is more than 30% below the median bid for this project"
    )

    columns = [
        "proposal_id",
        "project_id",
        "company_name",
        "quoted_cost_inr",
        "project_bid_median_inr",
        "project_cost_difference_pct",
        "same_project_cost_flag",
        "same_project_cost_reason",
    ]

    result = df[columns].copy()

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUT_PATH, index=False)

    print("=== SAME-PROJECT COST COMPARISON ===")
    print(f"Proposals analysed: {len(result)}")
    print(f"Projects analysed: {result['project_id'].nunique()}")
    print(f"Threshold: {DEVIATION_THRESHOLD_PCT:.0f}%")
    print(
        "Proposals flagged for review: "
        f"{int(result['same_project_cost_flag'].sum())}"
    )

    print("\n=== FLAG REASONS ===")
    print(
        result.loc[
            result["same_project_cost_flag"],
            "same_project_cost_reason",
        ].value_counts().to_string()
    )

    print("\n=== FIRST 15 FLAGGED PROPOSALS ===")
    flagged = result[result["same_project_cost_flag"]]

    if flagged.empty:
        print("No proposals flagged.")
    else:
        print(
            flagged.sort_values(
                "project_cost_difference_pct",
                key=lambda s: s.abs(),
                ascending=False,
            )[columns]
            .head(15)
            .to_string(index=False)
        )

    print(f"\nSaved report to: {OUT_PATH}")
    print("Flags are review signals, not proof of fraud.")


if __name__ == "__main__":
    run()
