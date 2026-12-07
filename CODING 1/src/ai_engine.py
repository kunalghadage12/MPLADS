
"""
MPLADS proposal evaluation starter engine.

Important:
- The included CSV files contain synthetic demonstration data,
  not real MPLADS records.
- Flags are review signals, not findings of fraud.
- Do not use rankings for real procurement until criteria
  are validated with domain experts.
"""

from pathlib import Path
from difflib import SequenceMatcher
import re
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data" / "raw"


def normalize_text(value):
    """Normalize text for simple duplicate checks."""
    value = str(value).lower().strip()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def load_data():
    """Load proposal and historical project datasets."""
    proposals = pd.read_csv(DATA_DIR / "sample_proposals.csv")
    history = pd.read_csv(DATA_DIR / "historical_projects.csv")

    proposals["mandatory_compliance"] = (
        proposals["mandatory_compliance"]
        .astype(str)
        .str.lower()
        .isin(["true", "1", "yes"])
    )

    return proposals, history


def detect_duplicates(proposals):
    """
    Detect exact and near-duplicate proposal candidates.

    Exact duplicates:
    Same project, cost, duration, technical score
    and specifications.

    Near-duplicates:
    Same project, similar company names and specifications,
    with small differences allowed in cost and duration.

    These are review signals, not proof of fraud.
    """
    df = proposals.copy()

    df["_spec_norm"] = df["specifications"].map(normalize_text)
    df["_company_norm"] = df["company_name"].map(normalize_text)

    results = []

    # Compare proposals only within the same project.
    for project_id, group in df.groupby("project_id"):
        records = group.to_dict("records")

        for i in range(len(records)):
            for j in range(i + 1, len(records)):
                a = records[i]
                b = records[j]

                # Check exact match across proposal details.
                exact = (
                    a["quoted_cost_inr"] == b["quoted_cost_inr"]
                    and a["duration_days"] == b["duration_days"]
                    and a["technical_score_0_100"]
                    == b["technical_score_0_100"]
                    and a["_spec_norm"] == b["_spec_norm"]
                )

                # Calculate company-name and specification similarity.
                company_similarity = SequenceMatcher(
                    None,
                    a["_company_norm"],
                    b["_company_norm"],
                ).ratio()

                spec_similarity = SequenceMatcher(
                    None,
                    a["_spec_norm"],
                    b["_spec_norm"],
                ).ratio()

                # Calculate relative cost difference.
                cost_a = float(a["quoted_cost_inr"])
                cost_b = float(b["quoted_cost_inr"])
                max_cost = max(abs(cost_a), abs(cost_b), 1.0)

                cost_difference = abs(cost_a - cost_b) / max_cost

                # Calculate relative duration difference.
                duration_a = float(a["duration_days"])
                duration_b = float(b["duration_days"])

                max_duration = max(
                    abs(duration_a),
                    abs(duration_b),
                    1.0,
                )

                duration_difference = (
                    abs(duration_a - duration_b) / max_duration
                )

                # Near-duplicate criteria.
                near = (
                    company_similarity >= 0.80
                    and spec_similarity >= 0.85
                    and cost_difference <= 0.10
                    and duration_difference <= 0.10
                )

                if exact or near:
                    if exact:
                        duplicate_type = "Exact"
                        reason = (
                            "Exact duplicate candidate: same project, "
                            "cost, duration, technical score and "
                            "normalized specifications"
                        )
                    else:
                        duplicate_type = "Near-duplicate"
                        reason = (
                            "Near-duplicate candidate: similar company "
                            "name and specifications, with cost and "
                            "duration within 10%"
                        )

                    results.append({
                        "proposal_id": a["proposal_id"],
                        "matched_proposal_id": b["proposal_id"],
                        "project_id": project_id,
                        "company_name": a["company_name"],
                        "matched_company_name": b["company_name"],
                        "duplicate_type": duplicate_type,
                        "company_similarity": round(
                            company_similarity, 3
                        ),
                        "specification_similarity": round(
                            spec_similarity, 3
                        ),
                        "duplicate_reason": reason,
                    })

    columns = [
        "proposal_id",
        "matched_proposal_id",
        "project_id",
        "company_name",
        "matched_company_name",
        "duplicate_type",
        "company_similarity",
        "specification_similarity",
        "duplicate_reason",
    ]

    return pd.DataFrame(results, columns=columns)


def detect_cost_anomalies(proposals, history, tolerance=0.30):
    """
    Compare each quote with the historical median cost for its category.

    Cost anomaly threshold remains 30%.
    Adds a provisional cost risk level for explanation.

    Flags are review signals, not proof of fraud.
    """
    medians = history.groupby("project_category")[
        "actual_cost_inr"
    ].median()

    df = proposals.copy()

    df["historical_median_cost_inr"] = (
        df["project_category"].map(medians)
    )

    # Ensure the historical benchmark is valid and positive.
    valid_median = (
        df["historical_median_cost_inr"].notna()
        & (df["historical_median_cost_inr"] > 0)
    )

    # Initialize the percentage difference as missing.
    df["cost_difference_pct"] = float("nan")

    # Calculate percentage difference only where the median is valid.
    df.loc[valid_median, "cost_difference_pct"] = (
        (
            df.loc[valid_median, "quoted_cost_inr"]
            - df.loc[valid_median, "historical_median_cost_inr"]
        )
        / df.loc[valid_median, "historical_median_cost_inr"]
        * 100
    )

    difference = df["cost_difference_pct"]

    # Preserve the original anomaly rule: deviation greater than 30%.
    df["cost_anomaly"] = (
        valid_median
        & difference.abs().gt(tolerance * 100)
    )

    # Categorize the size of the deviation.
    # These are provisional review levels, not fraud probabilities.
    df["cost_risk_level"] = "Normal range"

    df.loc[
        ~valid_median,
        "cost_risk_level"
    ] = "Insufficient historical data"

    df.loc[
        valid_median & difference.abs().gt(60),
        "cost_risk_level"
    ] = "High deviation"

    df.loc[
        valid_median
        & difference.abs().gt(tolerance * 100)
        & difference.abs().le(60),
        "cost_risk_level"
    ] = "Moderate deviation"

    # Explain the direction of the deviation.
    df["cost_flag_reason"] = ""

    df.loc[
        df["cost_anomaly"] & difference.gt(0),
        "cost_flag_reason"
    ] = "Quote is unusually high versus historical median"

    df.loc[
        df["cost_anomaly"] & difference.lt(0),
        "cost_flag_reason"
    ] = "Quote is unusually low versus historical median"

    df.loc[
        ~valid_median,
        "cost_flag_reason"
    ] = "No valid historical median available for comparison"

    return df[[
        "proposal_id",
        "project_id",
        "company_name",
        "quoted_cost_inr",
        "historical_median_cost_inr",
        "cost_difference_pct",
        "cost_anomaly",
        "cost_risk_level",
        "cost_flag_reason",
    ]]


def rank_proposals(proposals, history):
    """
    Transparent baseline ranking, not a trained ML prediction.

    Excludes proposals that fail mandatory compliance.
    Scores cost, duration and declared technical score within each project.
    Weights are provisional and need domain validation.
    """
    df = proposals.copy()

    medians = history.groupby("project_category")[
        "actual_cost_inr"
    ].median()

    df["historical_median_cost_inr"] = (
        df["project_category"].map(medians)
    )

    df["eligible"] = df["mandatory_compliance"]

    def minmax_score(series, lower_is_better=True):
        """Convert values to scores between 0 and 100."""
        lo = series.min()
        hi = series.max()

        if hi == lo:
            return pd.Series(
                [100.0] * len(series),
                index=series.index,
            )

        score = (series - lo) / (hi - lo) * 100

        return 100 - score if lower_is_better else score

    df["cost_score"] = df.groupby("project_id")[
        "quoted_cost_inr"
    ].transform(minmax_score)

    df["duration_score"] = df.groupby("project_id")[
        "duration_days"
    ].transform(minmax_score)

    df["technical_score"] = (
        df["technical_score_0_100"].clip(0, 100)
    )

    df["recommendation_score"] = (
        0.40 * df["cost_score"]
        + 0.20 * df["duration_score"]
        + 0.40 * df["technical_score"]
    )

    df.loc[
        ~df["eligible"],
        "recommendation_score"
    ] = pd.NA

    df["rank_within_project"] = (
        df[df["eligible"]]
        .groupby("project_id")["recommendation_score"]
        .rank(method="min", ascending=False)
    )

    df["recommendation_note"] = df.apply(
        lambda r: (
            "Not ranked: mandatory compliance not met"
            if not r["eligible"]
            else (
                "Highest baseline score among eligible bids; "
                "human review required"
                if r["rank_within_project"] == 1
                else (
                    "Eligible; compare score and risk flags "
                    "before deciding"
                )
            )
        ),
        axis=1,
    )

    return df.sort_values(
        [
            "project_id",
            "rank_within_project",
            "proposal_id",
        ],
        na_position="last",
    )


def run():
    """Run duplicate checks, cost checks and proposal ranking."""
    proposals, history = load_data()

    duplicates = detect_duplicates(proposals)
    anomalies = detect_cost_anomalies(proposals, history)
    rankings = rank_proposals(proposals, history)

    out = BASE_DIR / "data" / "processed"
    out.mkdir(parents=True, exist_ok=True)

    duplicates.to_csv(
        out / "duplicate_flags.csv",
        index=False,
    )

    anomalies.to_csv(
        out / "cost_anomaly_flags.csv",
        index=False,
    )

    rankings.to_csv(
        out / "proposal_rankings.csv",
        index=False,
    )

    print("\n=== DUPLICATE CANDIDATES ===")

    if duplicates.empty:
        print("None found")
    else:
        print(duplicates.to_string(index=False))
        print(
            "\nExact duplicate pairs:",
            (duplicates["duplicate_type"] == "Exact").sum(),
        )
        print(
            "Near-duplicate pairs:",
            (duplicates["duplicate_type"] == "Near-duplicate").sum(),
        )

    print("\n=== COST ANOMALIES ===")

    flagged = anomalies[anomalies["cost_anomaly"]]

    if flagged.empty:
        print("None found")
    else:
        print(flagged.to_string(index=False))

    print("\n=== COST RISK LEVEL SUMMARY ===")
    print(
        anomalies["cost_risk_level"]
        .value_counts()
        .to_string()
    )

    print("\n=== PROPOSAL RANKINGS ===")

    print(
        rankings[[
            "project_id",
            "company_name",
            "eligible",
            "recommendation_score",
            "rank_within_project",
            "recommendation_note",
        ]].to_string(index=False)
    )

    print(f"\nSaved CSV reports to: {out}")


if __name__ == "__main__":
    run()
