# S1 — CNINFO listed-company announcements

## Scope
S1 implements announcement metadata collection from CNINFO's public website search, page traversal, normalization, raw-record retention, SQLite persistence, idempotent deduplication, task outcome tracking, and optional PDF download/text extraction. News, research reports, policy feeds, AI analysis, and trading are out of scope.

## Source contract
- Search page: https://www.cninfo.com.cn/new/fulltextSearch
- Observed website search endpoint: POST https://www.cninfo.com.cn/new/fulltextSearch/full
- PDF host: https://static.cninfo.com.cn/
- The endpoint is an undocumented website interface, not a versioned public API. Request parameters and response fields may change. Validate the current live contract before enabling unattended collection.
- Expected response fields: announcements (list), optional totalpages; record fields include announcementId, announcementTitle, announcementTime, secCode, secName, and adjunctUrl.

## Run (PowerShell)
```powershell
finance-collector init
finance-collector collect announcements --start-date 2026-12-01 --end-date 2026-12-12 --max-pages 2
```
Add --stock-code 600000 to filter one company. PDF download is opt-in with --download-pdf. Confirm that the intended download, storage, and use comply with CNINFO terms and document rights before enabling it.

Start with a short date range and small page limit. The client applies a request interval and bounded retries, but this does not establish permission for high-volume or commercial use. Stop on HTTP 403/429 or a response-schema change; do not attempt to evade access controls.

## Persistence
- finance_sources: CNINFO source identity.
- finance_collection_tasks: one task per run, counts, and terminal status.
- finance_raw_records: raw JSON records with SHA-256 identity.
- finance_articles: normalized announcement metadata, deduplicated by stable content hash and source identity.
- finance_article_stocks: explicit stock code returned by the source.
- finance_documents: optional PDF path, hash, size, and extracted text.

Timestamps are stored as UTC ISO-8601. Epoch-millisecond announcement timestamps are converted to UTC. Missing fields are left empty rather than guessed. Local PDF files, database files, raw archives, and logs are excluded from Git.

## Validation boundary
Unit tests use deterministic fixtures and make no network calls. Passing them proves parsing, pagination control flow, and database idempotency only; it does not prove the live CNINFO endpoint remains compatible. Run a controlled live smoke test locally before relying on collection.
