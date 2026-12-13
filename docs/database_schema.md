# Database schema

Initial migration: `src/finance_collector/storage/migrations/001_initial.sql`.

Core tables: `finance_sources`, `finance_articles`, `finance_article_stocks`, `finance_documents`, `finance_article_relations`, `finance_collection_tasks`, `finance_raw_records`, `finance_article_versions`, `schema_migrations`.

SQLite uses WAL, foreign keys, busy timeout, UTC ISO-8601 timestamps, and versioned SQL migrations. Raw PDF files are stored on disk; SQLite stores paths and SHA-256 hashes. `source_item_id` may be NULL; application-level deduplication must then use normalized URL and/or content hash.
