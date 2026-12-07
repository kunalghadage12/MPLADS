
"""Combined MPLADS proposal review engine.

Supports both synthetic CSV data and live website proposals.

Combines:
1. Duplicate detection
2. Historical cost anomaly detection
3. Same-project bid comparison
4. Isolation Forest anomaly detection
5. Proposal ranking

All flags are review signals, not proof of fraud.
Recommendations require human approval.
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from ai_engine import (
    load_data,
    detect_duplicates,
    detect_cost_anomalies,
    rank_proposals,
)


BASE_DIR = Path(__file__).resolve().parents[1]
OUT_DIR = BASE_DIR / "data" / "processed"
MODEL_PATH = OUT_DIR / "isolation_forest_model.joblib"

SAME_PROJECT_THRESHOLD_PCT = 30.0
HISTORICAL_COST_TOLERANCE = 0.50


# --------------------------------------------------
# MACHINE LEARNING ANOMALY DETECTION
# --------------------------------------------------

def detect_ml_anomalies(
    proposals: pd.DataFrame,
    history: pd.DataFrame,
) -> pd.DataFrame:

    """Score proposals using the saved Isolation Forest model."""

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Saved model not found: {MODEL_PATH}\n"
            "Run: python src/train_anomaly_model.py"
        )

    if proposals.empty:
        return pd.DataFrame(columns=[
            "proposal_id",
            "isolation_forest_flag",
            "anomaly_score",
        ])

    saved = joblib.load(MODEL_PATH)

    model = saved["model"]
    scaler = saved["scaler"]
    features = saved["features"]

    df = proposals.copy()

    medians = history.groupby("project_category")[
        "actual_cost_inr"
    ].median()

    df["historical_median_cost_inr"] = (
        df["project_category"].map(medians)
    )

    df["cost_vs_history_pct"] = (
        (
            df["quoted_cost_inr"]
            - df["historical_median_cost_inr"]
        )
        / df["historical_median_cost_inr"]
    ) * 100

    X = df[features].copy()

    X["quoted_cost_inr"] = np.log1p(
        X["quoted_cost_inr"].clip(lower=0)
    )

    X = X.replace([np.inf, -np.inf], np.nan)
    X = X.fillna(X.median()).fillna(0)

    X_scaled = scaler.transform(X)

    predictions = model.predict(X_scaled)
    decision_scores = model.decision_function(X_scaled)

    result = df[
        ["proposal_id", "project_id", "company_name"]
    ].copy()

    result["isolation_forest_flag"] = [
        "Review" if prediction == -1
        else "No anomaly flagged"
        for prediction in predictions
    ]

    # Higher score means a more unusual proposal.
    # It is NOT a probability of fraud.
    result["anomaly_score"] = -decision_scores

    return result[
        [
            "proposal_id",
            "isolation_forest_flag",
            "anomaly_score",
        ]
    ]


# --------------------------------------------------
# SAME-PROJECT COST COMPARISON
# --------------------------------------------------

def detect_same_project_cost(
    proposals: pd.DataFrame,
) -> pd.DataFrame:

    """Compare each quote with the median quote for its project."""

    df = proposals.copy()

    if df.empty:
        return pd.DataFrame(columns=[
            "proposal_id",
            "project_bid_median_inr",
            "project_cost_difference_pct",
            "same_project_cost_flag",
            "same_project_cost_reason",
        ])

    df["quoted_cost_inr"] = pd.to_numeric(
        df["quoted_cost_inr"],
        errors="coerce",
    )

    df["project_bid_median_inr"] = (
        df.groupby("project_id")["quoted_cost_inr"]
        .transform("median")
    )

    df["project_cost_difference_pct"] = (
        (
            df["quoted_cost_inr"]
            - df["project_bid_median_inr"]
        )
        / df["project_bid_median_inr"].replace(0, np.nan)
    ) * 100

    df["same_project_cost_flag"] = (
        df["project_cost_difference_pct"].abs()
        > SAME_PROJECT_THRESHOLD_PCT
    ).fillna(False)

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
        f"Quote is more than "
        f"{SAME_PROJECT_THRESHOLD_PCT:.0f}% above the median "
        "bid for this project"
    )

    df.loc[low_mask, "same_project_cost_reason"] = (
        f"Quote is more than "
        f"{SAME_PROJECT_THRESHOLD_PCT:.0f}% below the median "
        "bid for this project"
    )

    return df[
        [
            "proposal_id",
            "project_bid_median_inr",
            "project_cost_difference_pct",
            "same_project_cost_flag",
            "same_project_cost_reason",
        ]
    ]


# --------------------------------------------------
# EXPLANATION HELPERS
# --------------------------------------------------

def format_cost_reason(row):

    if not bool(row.get("cost_anomaly", False)):
        return ""

    quote = row.get("quoted_cost_inr")
    median = row.get("historical_median_cost_inr")
    difference = row.get("cost_difference_pct")
    risk_level = row.get("cost_risk_level", "Unknown")

    if pd.isna(quote) or pd.isna(median) or pd.isna(difference):
        return "Quote flagged by the historical cost rule"

    direction = "higher" if difference > 0 else "lower"

    return (
        f"{risk_level}: quoted cost is "
        f"{abs(difference):.1f}% {direction} than the historical "
        f"median (quote: Rs. {quote:,.0f}; "
        f"historical median: Rs. {median:,.0f})"
    )


def make_reasons(row):

    reasons = []

    if bool(row.get("duplicate_candidate", False)):

        detail = row.get("duplicate_reason", "")

        if pd.notna(detail) and str(detail).strip():
            reasons.append(
                f"Possible duplicate: {str(detail).strip()}"
            )
        else:
            reasons.append("Possible duplicate proposal")

    if bool(row.get("cost_anomaly", False)):
        reasons.append(
            format_cost_reason(row)
            or "Cost differs from historical expectations"
        )

    if bool(row.get("same_project_cost_flag", False)):

        detail = row.get("same_project_cost_reason", "")

        if pd.notna(detail) and str(detail).strip():
            reasons.append(str(detail).strip())
        else:
            reasons.append(
                "Quote differs substantially from other bids "
                "for the same project"
            )

    if row.get("isolation_forest_flag") == "Review":
        reasons.append(
            "ML model detected an unusual combination of features"
        )

    if not bool(row.get("eligible", False)):
        reasons.append(
            "Mandatory compliance or eligibility requirements not met"
        )

    if not reasons:
        reasons.append(
            "No flags from current checks; normal review is still required"
        )

    return "; ".join(reasons)


def get_recommendation_status(row):

    eligible = (
        pd.notna(row.get("eligible"))
        and bool(row.get("eligible"))
    )

    if not eligible:
        return "Not Eligible"

    rank = pd.to_numeric(
        row.get("rank_within_project"),
        errors="coerce",
    )

    if pd.isna(rank):
        return "Ranking Unavailable"

    if rank == 1:

        if bool(row.get("review_required", False)):
            return "Suspicious - Review Required"

        return "Recommended - Human Approval Required"

    return "Alternative Option"


# --------------------------------------------------
# MAIN ANALYSIS FUNCTION
# --------------------------------------------------

def analyze_proposals(
    proposals: pd.DataFrame,
    history: pd.DataFrame,
    save_reports: bool = False,
) -> pd.DataFrame:

    """Analyse any supplied proposal DataFrame.

    This function can receive either synthetic proposals
    or proposals fetched from the website database.

    Required proposal fields:
    proposal_id, project_id, company_name,
    quoted_cost_inr, duration_days,
    technical_score_0_100, specifications,
    mandatory_compliance, project_category.
    """

    if proposals.empty:
        return pd.DataFrame()

    proposals = proposals.copy()
    history = history.copy()

    required_columns = [
        "proposal_id",
        "project_id",
        "company_name",
        "quoted_cost_inr",
        "duration_days",
        "technical_score_0_100",
        "specifications",
        "mandatory_compliance",
        "project_category",
    ]

    missing = [
        column for column in required_columns
        if column not in proposals.columns
    ]

    if missing:
        raise ValueError(
            "Missing required proposal columns: "
            + ", ".join(missing)
        )

    # Ensure numeric data is valid.
    proposals["quoted_cost_inr"] = pd.to_numeric(
        proposals["quoted_cost_inr"],
        errors="coerce",
    )

    proposals["duration_days"] = pd.to_numeric(
        proposals["duration_days"],
        errors="coerce",
    )

    proposals["technical_score_0_100"] = pd.to_numeric(
        proposals["technical_score_0_100"],
        errors="coerce",
    )

    # 1. Duplicate detection.
    duplicates = detect_duplicates(proposals)

    # 2. Historical cost detection.
    cost_anomalies = detect_cost_anomalies(
        proposals,
        history,
        tolerance=HISTORICAL_COST_TOLERANCE,
    )

    # 3. Proposal rankings.
    rankings = rank_proposals(proposals, history)

    # 4. Same-project cost comparison.
    same_project_costs = detect_same_project_cost(proposals)

    # 5. Isolation Forest.
    ml_results = detect_ml_anomalies(proposals, history)

    # 6. Collect duplicate proposal IDs.
    duplicate_ids = set()
    duplicate_reasons = {}

    if not duplicates.empty:

        for _, row in duplicates.iterrows():

            first_id = str(row["proposal_id"])
            second_id = str(row["matched_proposal_id"])

            reason = str(row.get("duplicate_reason", "") or "")

            duplicate_ids.add(first_id)
            duplicate_ids.add(second_id)

            duplicate_reasons.setdefault(
                first_id, []
            ).append(reason)

            duplicate_reasons.setdefault(
                second_id, []
            ).append(reason)

    duplicate_reasons = {
        proposal_id: "; ".join(dict.fromkeys(reasons))
        for proposal_id, reasons in duplicate_reasons.items()
    }

    report = proposals.copy()

    report_ids = report["proposal_id"].astype(str)

    report["duplicate_candidate"] = report_ids.isin(
        duplicate_ids
    )

    report["duplicate_reason"] = report_ids.map(
        duplicate_reasons
    ).fillna("")

    # 7. Merge historical cost results.
    cost_columns = [
        "proposal_id",
        "historical_median_cost_inr",
        "cost_difference_pct",
        "cost_anomaly",
        "cost_risk_level",
        "cost_flag_reason",
    ]

    report = report.merge(
        cost_anomalies[cost_columns],
        on="proposal_id",
        how="left",
        suffixes=("", "_rule"),
    )

    # 8. Merge same-project cost results.
    report = report.merge(
        same_project_costs,
        on="proposal_id",
        how="left",
    )

    # 9. Merge ML results.
    report = report.merge(
        ml_results[
            [
                "proposal_id",
                "isolation_forest_flag",
                "anomaly_score",
            ]
        ],
        on="proposal_id",
        how="left",
    )

    # 10. Merge rankings.
    ranking_columns = [
        "proposal_id",
        "eligible",
        "recommendation_score",
        "rank_within_project",
        "recommendation_note",
    ]

    report = report.merge(
        rankings[ranking_columns],
        on="proposal_id",
        how="left",
    )

    # Standardise Boolean flags.
    for column in [
        "duplicate_candidate",
        "cost_anomaly",
        "same_project_cost_flag",
    ]:

        report[column] = (
            report[column].fillna(False).astype(bool)
        )

    report["eligible"] = (
        report["eligible"].fillna(False).astype(bool)
    )

    report["ml_anomaly"] = report[
        "isolation_forest_flag"
    ].eq("Review")

    # 11. Final review requirement.
    report["review_required"] = (
        report["duplicate_candidate"]
        | report["cost_anomaly"]
        | report["same_project_cost_flag"]
        | report["ml_anomaly"]
        | ~report["eligible"]
    )

    report["review_reasons"] = report.apply(
        make_reasons,
        axis=1,
    )

    report["review_status"] = np.where(
        report["review_required"],
        "Review required",
        "No current flags",
    )

    report["recommendation_status"] = report.apply(
        get_recommendation_status,
        axis=1,
    )

    # Clearly disclose the temporary score.
    report["technical_score_note"] = (
        "Temporary assumed score (75), not an actual technical evaluation"
    )

    if save_reports:

        OUT_DIR.mkdir(parents=True, exist_ok=True)

        duplicates.to_csv(
            OUT_DIR / "duplicate_flags.csv",
            index=False,
        )

        cost_anomalies.to_csv(
            OUT_DIR / "cost_anomaly_flags.csv",
            index=False,
        )

        same_project_costs.to_csv(
            OUT_DIR / "same_project_cost_flags.csv",
            index=False,
        )

        rankings.to_csv(
            OUT_DIR / "proposal_rankings.csv",
            index=False,
        )

        ml_results.to_csv(
            OUT_DIR / "ml_anomaly_results.csv",
            index=False,
        )

        report.sort_values(
            ["review_required", "anomaly_score"],
            ascending=[False, False],
            na_position="last",
        ).to_csv(
            OUT_DIR / "combined_risk_report.csv",
            index=False,
        )

    return report


# --------------------------------------------------
# ORIGINAL SYNTHETIC DATASET TESTING
# --------------------------------------------------

def run():

    proposals, history = load_data()

    report = analyze_proposals(
        proposals,
        history,
        save_reports=True,
    )

    if report.empty:
        print("No proposals available for analysis.")
        return

    print("=== COMBINED MPLADS PROPOSAL REVIEW ===")

    print(f"Proposals analysed: {len(report)}")
    print(f"Projects analysed: {report['project_id'].nunique()}")

    print("ML model: loaded from saved model file")
    print("Dataset: synthetic demonstration data")

    print("Flags are review signals, not proof of fraud.")

    print("\n=== DUPLICATE CHECK ===")

    print(
        "Proposals in duplicate pairs: "
        f"{int(report['duplicate_candidate'].sum())}"
    )

    print("\n=== HISTORICAL COST CHECK ===")

    print(
        "Proposals flagged: "
        f"{int(report['cost_anomaly'].sum())}"
    )

    print("\n=== SAME-PROJECT COST CHECK ===")

    print(
        f"Deviation threshold: {SAME_PROJECT_THRESHOLD_PCT:.0f}%"
    )

    print(
        "Proposals flagged: "
        f"{int(report['same_project_cost_flag'].sum())}"
    )

    print("\n=== COST RISK LEVEL SUMMARY ===")

    print(
        report["cost_risk_level"]
        .fillna("Unknown")
        .value_counts()
        .to_string()
    )

    print("\n=== REVIEW SUMMARY ===")

    print(
        report["review_status"]
        .value_counts()
        .to_string()
    )

    print(
        "\nTotal proposals requiring review: "
        f"{int(report['review_required'].sum())}"
    )

    print("\n=== RECOMMENDATION STATUS SUMMARY ===")

    print(
        report["recommendation_status"]
        .value_counts()
        .to_string()
    )

    print("\n=== REVIEW CANDIDATES (FIRST 15) ===")

    display_cols = [
        "proposal_id",
        "project_id",
        "company_name",
        "cost_risk_level",
        "same_project_cost_flag",
        "review_status",
        "recommendation_status",
        "review_reasons",
        "anomaly_score",
    ]

    candidates = report[report["review_required"]]

    if not candidates.empty:

        print(
            candidates[display_cols]
            .head(15)
            .to_string(index=False)
        )

    else:
        print("No review candidates found.")

    print(
        "\nCombined report saved to: "
        f"{OUT_DIR / 'combined_risk_report.csv'}"
    )

    print("Separate reports have also been refreshed.")


if __name__ == "__main__":
    run()
