CREATE TABLE IF NOT EXISTS finance_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    adapter TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
    config_json TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS finance_articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL,
    source_item_id TEXT,
    article_type TEXT NOT NULL CHECK(article_type IN ('announcement','news','research','policy','macro','other')),
    title TEXT NOT NULL,
    content TEXT,
    summary TEXT,
    author TEXT,
    publisher TEXT,
    published_at TEXT,
    collected_at TEXT NOT NULL,
    original_url TEXT,
    document_url TEXT,
    content_hash TEXT NOT NULL,
    raw_json TEXT,
    status TEXT NOT NULL DEFAULT 'new',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(source_id) REFERENCES finance_sources(id),
    UNIQUE(source_id, source_item_id)
);
CREATE INDEX IF NOT EXISTS idx_articles_published ON finance_articles(published_at);
CREATE INDEX IF NOT EXISTS idx_articles_type_time ON finance_articles(article_type, published_at);
CREATE INDEX IF NOT EXISTS idx_articles_hash ON finance_articles(content_hash);
CREATE INDEX IF NOT EXISTS idx_articles_title ON finance_articles(title);

CREATE TABLE IF NOT EXISTS finance_article_stocks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL,
    stock_code TEXT NOT NULL,
    match_type TEXT NOT NULL CHECK(match_type IN ('explicit','alias','inferred')),
    confidence REAL CHECK(confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY(article_id) REFERENCES finance_articles(id) ON DELETE CASCADE,
    UNIQUE(article_id, stock_code, match_type)
);
CREATE INDEX IF NOT EXISTS idx_article_stocks_code ON finance_article_stocks(stock_code);

CREATE TABLE IF NOT EXISTS finance_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL,
    document_type TEXT NOT NULL,
    file_path TEXT,
    file_hash TEXT,
    file_size INTEGER,
    extracted_text TEXT,
    download_status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(article_id) REFERENCES finance_articles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS finance_article_relations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_article_id INTEGER NOT NULL,
    target_article_id INTEGER NOT NULL,
    relation_type TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(source_article_id) REFERENCES finance_articles(id),
    FOREIGN KEY(target_article_id) REFERENCES finance_articles(id),
    UNIQUE(source_article_id, target_article_id, relation_type),
    CHECK(source_article_id <> target_article_id)
);

CREATE TABLE IF NOT EXISTS finance_collection_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL,
    task_type TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    fetched_count INTEGER NOT NULL DEFAULT 0,
    inserted_count INTEGER NOT NULL DEFAULT 0,
    duplicate_count INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0,
    cursor_before TEXT,
    cursor_after TEXT,
    error_message TEXT,
    FOREIGN KEY(source_id) REFERENCES finance_sources(id)
);
CREATE INDEX IF NOT EXISTS idx_collection_tasks_source_time
ON finance_collection_tasks(source_id, started_at);

CREATE TABLE IF NOT EXISTS finance_raw_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL,
    task_id INTEGER,
    record_hash TEXT NOT NULL,
    content_type TEXT,
    raw_content TEXT,
    archive_path TEXT,
    collected_at TEXT NOT NULL,
    FOREIGN KEY(source_id) REFERENCES finance_sources(id),
    FOREIGN KEY(task_id) REFERENCES finance_collection_tasks(id),
    UNIQUE(source_id, record_hash)
);

CREATE TABLE IF NOT EXISTS finance_article_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL,
    version_number INTEGER NOT NULL,
    title TEXT NOT NULL,
    content TEXT,
    content_hash TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    FOREIGN KEY(article_id) REFERENCES finance_articles(id),
    UNIQUE(article_id, version_number)
);
