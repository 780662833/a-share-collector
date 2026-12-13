from datetime import datetime, timezone
import hashlib, json, sqlite3
from finance_collector.collectors.cninfo import Announcement

def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def ensure_cninfo_source(conn):
    now = utc_now()
    conn.execute("""INSERT INTO finance_sources(source_code,name,category,adapter,enabled,config_json,created_at,updated_at)
        VALUES('CNINFO','巨潮资讯','announcement','cninfo',1,'{}',?,?)
        ON CONFLICT(source_code) DO UPDATE SET updated_at=excluded.updated_at""", (now, now))
    return int(conn.execute("SELECT id FROM finance_sources WHERE source_code='CNINFO'").fetchone()[0])

def start_task(conn, source_id, cursor_before=None):
    cur = conn.execute("""INSERT INTO finance_collection_tasks(source_id,task_type,started_at,status,cursor_before)
        VALUES(?, 'announcement', ?, 'running', ?)""", (source_id, utc_now(), cursor_before))
    return int(cur.lastrowid)

def save_announcement(conn, source_id, task_id, item: Announcement):
    raw_json = json.dumps(item.raw, ensure_ascii=False, sort_keys=True)
    raw_hash = hashlib.sha256(raw_json.encode("utf-8")).hexdigest()
    conn.execute("""INSERT OR IGNORE INTO finance_raw_records
        (source_id,task_id,record_hash,content_type,raw_content,collected_at)
        VALUES(?,?,?,'application/json',?,?)""", (source_id, task_id, raw_hash, raw_json, utc_now()))
    exists = conn.execute("""SELECT id FROM finance_articles
        WHERE source_id=? AND (content_hash=? OR (? IS NOT NULL AND source_item_id=?))""",
        (source_id, item.content_hash, item.source_item_id, item.source_item_id)).fetchone()
    if exists:
        return "duplicate"
    now = utc_now()
    cur = conn.execute("""INSERT INTO finance_articles
        (source_id,source_item_id,article_type,title,publisher,published_at,collected_at,
         original_url,document_url,content_hash,raw_json,status,created_at,updated_at)
        VALUES(?,?,'announcement',?,'巨潮资讯',?,?,?,?,?,?,'new',?,?)""",
        (source_id, item.source_item_id, item.title, item.published_at, now, item.original_url,
         item.document_url, item.content_hash, raw_json, now, now))
    if item.stock_code:
        for code in (part.strip() for part in item.stock_code.split(",")):
            if code:
                conn.execute("""INSERT OR IGNORE INTO finance_article_stocks
                    (article_id,stock_code,match_type,confidence,created_at)
                    VALUES(?,?,'explicit',1.0,?)""", (cur.lastrowid, code, now))
    return "inserted"

def finish_task(conn, task_id, status, fetched, inserted, duplicates, errors=0, error_message=None, cursor_after=None):
    conn.execute("""UPDATE finance_collection_tasks SET finished_at=?,status=?,fetched_count=?,
        inserted_count=?,duplicate_count=?,error_count=?,error_message=?,cursor_after=? WHERE id=?""",
        (utc_now(), status, fetched, inserted, duplicates, errors, error_message, cursor_after, task_id))
