
import pandas as pd
import numpy as np

from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import precision_score, recall_score, f1_score


# Step 1: Load the datasets
proposals = pd.read_csv("data/raw/sample_proposals.csv")
history = pd.read_csv("data/raw/historical_projects.csv")


# Step 2: Calculate historical median cost by project category
history_medians = history.groupby("project_category")[
    "actual_cost_inr"
].median()


# Step 3: Calculate each proposal's cost difference from historical median
df = proposals.copy()

df["historical_median_cost_inr"] = df["project_category"].map(
    history_medians
)

df["cost_vs_history_pct"] = (
    (df["quoted_cost_inr"] - df["historical_median_cost_inr"])
    / df["historical_median_cost_inr"]
) * 100


# Step 4: Prepare features for the AI model
features = [
    "quoted_cost_inr",
    "duration_days",
    "technical_score_0_100",
    "cost_vs_history_pct"
]

X = df[features].copy()

# Reduce the effect of very large costs
X["quoted_cost_inr"] = np.log1p(
    X["quoted_cost_inr"].clip(lower=0)
)

# Handle missing or infinite values
X = X.replace([np.inf, -np.inf], np.nan)
X = X.fillna(X.median())


# Step 5: Standardize the features
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)


# Step 6: Get the synthetic anomaly labels for evaluation
y_true = df["synthetic_anomaly_label"].astype(int)


# Step 7: Compare different contamination settings
print("\n=== CONTAMINATION COMPARISON ===")
print("Dataset: Synthetic demonstration data")
print("These results do not measure verified real-world fraud.\n")

results = []

for contamination in [0.05, 0.08, 0.10, 0.20]:

    model = IsolationForest(
        n_estimators=200,
        contamination=contamination,
        random_state=42
    )

    predictions = model.fit_predict(X_scaled)

    # Isolation Forest returns -1 for anomalies and 1 for normal records
    y_pred = (predictions == -1).astype(int)

    precision = precision_score(
        y_true, y_pred, zero_division=0
    )

    recall = recall_score(
        y_true, y_pred, zero_division=0
    )

    f1 = f1_score(
        y_true, y_pred, zero_division=0
    )

    results.append({
        "Contamination": f"{contamination:.0%}",
        "Proposals Flagged": int(y_pred.sum()),
        "Precision": round(precision, 3),
        "Recall": round(recall, 3),
        "F1-Score": round(f1, 3)
    })

    print(f"Contamination: {contamination:.0%}")
    print(f"Proposals flagged: {y_pred.sum()} / {len(y_pred)}")
    print(f"Precision: {precision:.3f}")
    print(f"Recall:    {recall:.3f}")
    print(f"F1-score:  {f1:.3f}")
    print("-" * 35)


# Step 8: Display a summary for easier comparison
print("\n=== SUMMARY TABLE ===")
print(pd.DataFrame(results).to_string(index=False))

print("\nComparison completed.")
print("Your existing saved model has not been changed.")
