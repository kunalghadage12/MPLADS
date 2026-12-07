
from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = BASE_DIR / "data" / "raw" / "sample_proposals.csv"

data = pd.read_csv(DATA_PATH)

# Recreate the same development/test project split
project_labels = data.groupby("project_id")[
    "synthetic_anomaly_label"
].max()

import numpy as np

rng = np.random.RandomState(42)
development_projects = []

for label in [0, 1]:
    ids = project_labels[project_labels == label].index.to_numpy()
    rng.shuffle(ids)
    n_test = round(len(ids) * 0.20)
    development_projects.extend(ids[n_test:])

development = data[
    data["project_id"].isin(development_projects)
].copy()

splitter = StratifiedGroupKFold(
    n_splits=4,
    shuffle=True,
    random_state=123,
)

X = development[["project_id"]]
y = development["synthetic_anomaly_label"].astype(int)
groups = development["project_id"]

print("=== VALIDATION FOLD CHECK ===")
print("Development projects:", development["project_id"].nunique())

for fold, (train_idx, val_idx) in enumerate(
    splitter.split(X, y, groups=groups), start=1
):
    train_projects = set(groups.iloc[train_idx])
    val_projects = set(groups.iloc[val_idx])

    overlap = train_projects.intersection(val_projects)

    print(f"\nFold {fold}")
    print("Training projects:", len(train_projects))
    print("Validation projects:", len(val_projects))
    print("Overlapping projects:", len(overlap))
    print("Training proposals:", len(train_idx))
    print("Validation proposals:", len(val_idx))

    if overlap:
        raise RuntimeError("Project leakage detected!")

print("\nAll folds passed the project-separation check.")
