from src.ai_engine import load_data, detect_duplicates, detect_cost_anomalies, rank_proposals

def test_data_loads():
    proposals, history = load_data()
    assert len(proposals) > 0
    assert len(history) > 0

def test_duplicate_candidates_exist():
    proposals, _ = load_data()
    duplicates = detect_duplicates(proposals)
    assert not duplicates.empty

def test_anomaly_columns_exist():
    proposals, history = load_data()
    result = detect_cost_anomalies(proposals, history)
    assert "cost_anomaly" in result.columns
    assert "cost_difference_pct" in result.columns

def test_noncompliant_bids_not_ranked():
    proposals, history = load_data()
    ranked = rank_proposals(proposals, history)
    noncompliant = ranked[~ranked["mandatory_compliance"]]
    assert noncompliant["recommendation_score"].isna().all()
