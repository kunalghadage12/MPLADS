
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
MODEL_PATH = BASE_DIR / "data" / "processed" / "isolation_forest_model.joblib"

# Load the saved model and scaler
saved = joblib.load(MODEL_PATH)
model = saved["model"]
print("Model contamination:", model.contamination)
scaler = saved["scaler"]
features = saved["features"]

# Example proposal for testing only — synthetic values
proposal = {
    "quoted_cost_inr": 5000000,
    "duration_days": 180,
    "technical_score_0_100": 75,
    "cost_vs_history_pct": 10,
}

# Prepare features in the same way as training
X = pd.DataFrame([proposal])[features]
X["quoted_cost_inr"] = np.log1p(X["quoted_cost_inr"].clip(lower=0))

# Use the saved scaler and model
X_scaled = scaler.transform(X)
prediction = model.predict(X_scaled)[0]
score = -model.decision_function(X_scaled)[0]

print("=== SAVED MODEL TEST ===")
print("Quoted cost:", proposal["quoted_cost_inr"])
print("Prediction:", "Review" if prediction == -1 else "No anomaly flagged")
print("Anomaly score:", round(float(score), 4))
print("\nNote: This is a synthetic test, not a verified fraud decision.")
