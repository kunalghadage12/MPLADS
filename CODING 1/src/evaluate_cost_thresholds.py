
from sklearn.metrics import precision_score, recall_score, f1_score

from ai_engine import load_data, detect_cost_anomalies


def main():
    proposals, history = load_data()

    y_true = proposals["synthetic_anomaly_label"].astype(int)

    print("=== HISTORICAL COST THRESHOLD COMPARISON ===")
    print("Dataset: synthetic demonstration data")
    print("Threshold | Flagged | TP | FP | FN | Precision | Recall | F1")
    print("-" * 75)

    for threshold in [0.30, 0.40, 0.50, 0.60]:
        results = detect_cost_anomalies(
            proposals,
            history,
            tolerance=threshold,
        )

        # Keep predictions in the same proposal order.
        results = proposals[["proposal_id"]].merge(
            results[["proposal_id", "cost_anomaly"]],
            on="proposal_id",
            how="left",
            validate="one_to_one",
        )

        y_pred = results["cost_anomaly"].astype(bool).astype(int)

        tp = int(((y_true == 1) & (y_pred == 1)).sum())
        fp = int(((y_true == 0) & (y_pred == 1)).sum())
        fn = int(((y_true == 1) & (y_pred == 0)).sum())

        precision = precision_score(
            y_true, y_pred, zero_division=0
        )
        recall = recall_score(
            y_true, y_pred, zero_division=0
        )
        f1 = f1_score(
            y_true, y_pred, zero_division=0
        )

        print(
            f"{threshold:>7.0%}   | {int(y_pred.sum()):>7} |"
            f" {tp:>2} | {fp:>2} | {fn:>2} |"
            f" {precision:>9.3f} | {recall:>6.3f} | {f1:.3f}"
        )

    print(
        "\nReminder: these results compare cost flags with planted "
        "synthetic labels, not verified fraud."
    )


if __name__ == "__main__":
    main()
