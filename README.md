# A-Share Finance Collector

Standalone Python collector for China A-share announcements, financial news, policy information, research-report metadata, and selected macro data. v1 focuses on collection, normalization, provenance, deduplication, and SQLite storage. AI analysis and trading are out of scope.

## Requirements
- 64-bit Windows recommended
- Python 3.13 recommended (Python >=3.11.5)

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

## S1: CNINFO announcements
```powershell
finance-collector collect announcements --start-date 2026-12-01 --end-date 2026-12-12 --max-pages 2
```
Use `--stock-code 600000` for one issuer. PDF download is opt-in with `--download-pdf`; confirm source terms and document rights before using it. CNINFO's search endpoint is an undocumented website interface, not a stable/versioned API. Start with a small date range and page limit and perform a live smoke test before unattended use. See [S1 implementation notes](docs/s1_cninfo.md).

## Current implementation status
S0 scaffold and S1 CNINFO announcement collector implemented. Other source adapters remain pending validation.

## Project docs
- `docs/architecture.md`
- `docs/data_sources.md`
- `docs/database_schema.md`
- `docs/acceptance.md`
- `docs/s1_cninfo.md`
