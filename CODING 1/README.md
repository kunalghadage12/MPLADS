# MPLADS Proposal Evaluation AI — Starter

This starter project is for research/prototyping. Its data is synthetic and does not represent actual MPLADS records.

## Setup (Windows PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python src/ai_engine.py
```

If `python` is not recognized, try `py` instead of `python`.

## Modules in this first version
- Exact duplicate candidate detection
- Cost anomaly flags against historical category medians
- Transparent baseline proposal ranking that excludes bids failing mandatory compliance

## Important limitations
- Historical comparison currently uses category-level median costs only. A real research system must account for quantity, geography, project scope, inflation/date, materials, taxes and specifications.
- Duplicate matching is deliberately conservative; similarity does not prove collusion or fraud.
- Ranking weights are placeholders and must be validated with domain experts / tender rules.
- Synthetic examples are for testing code only. Do not claim model accuracy or use results for real procurement.
