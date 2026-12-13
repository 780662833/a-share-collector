# A-Share Finance Collector

Standalone Python collector for China A-share announcements, financial news, policy information, research-report metadata, and selected macro data. v1 focuses on collection, normalization, provenance, deduplication, and SQLite storage. AI analysis and trading are out of scope.

## Requirements
- 64-bit Windows recommended
- Python 3.13 recommended (AKShare currently requires Python >=3.11.5)

## Install (PowerShell)
```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

## Initialize and check
```powershell
finance-collector --help
finance-collector init
finance-collector health
finance-collector sources
```

Equivalent module invocation:
```powershell
python -m finance_collector init
```

## Current implementation status
S0 scaffold only. Data-source adapters are deliberately disabled until their live endpoint, response schema, incremental behavior, rate limits, and usage terms are verified. Do not treat configured source candidates as production-ready.

## Project docs
- `docs/architecture.md`
- `docs/data_sources.md`
- `docs/database_schema.md`
- `docs/acceptance.md`
# a-share-collector
