# Architecture

Standalone Windows-first Python collector. Data flow: source adapters -> raw capture -> normalization/validation -> deduplication -> SQLite -> CLI/query/export. AI analysis, trading, and strategy execution are explicitly out of scope for v1.

## Reliability rules
- Each source runs independently.
- Source calls have bounded timeouts and retries.
- Respect published rate limits and access controls; no proxy rotation or access-control bypass.
- Store UTC timestamps and retain source-local timestamps when available.
- Keep raw payloads and normalized records distinguishable.
- One SQLite writer queue/process in v1; WAL is enabled for reader concurrency.
- Do not overwrite corrected announcements; append a version when a change is detected.
