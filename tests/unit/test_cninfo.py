from datetime import date
from pathlib import Path

from finance_collector.collectors.cninfo import CNInfoClient, normalize_announcement
from finance_collector.storage.database import initialize_database, connect
from finance_collector.storage.repository import ensure_cninfo_source, start_task, save_announcement


def test_normalize_cninfo_record():
    item = normalize_announcement({
        "announcementId": "123", "announcementTitle": "年度报告",
        "secCode": "600000", "announcementTime": 1760000000000,
        "adjunctUrl": "finalpage/a.pdf",
    })
    assert item.source_item_id == "123"
    assert item.document_url == "https://static.cninfo.com.cn/finalpage/a.pdf"
    assert item.stock_code == "600000"
    assert item.published_at.endswith("+00:00")


def test_pagination_and_empty_page(monkeypatch):
    client = CNInfoClient(min_interval=0, max_retries=0)
    pages = [
        {"announcements": [{"announcementId": "1", "announcementTitle": "A"}], "totalpages": 2},
        {"announcements": [{"announcementId": "2", "announcementTitle": "B"}], "totalpages": 2},
    ]
    monkeypatch.setattr(client, "fetch_page", lambda *args, **kwargs: pages.pop(0))
    result = list(client.iter_announcements(date(2026, 1, 1), date(2026, 1, 2), page_size=1))
    assert [x.source_item_id for x in result] == ["1", "2"]


def test_persist_is_idempotent(tmp_path):
    root = Path(__file__).resolve().parents[2]
    db = tmp_path / "test.db"
    initialize_database(db, root / "src/finance_collector/storage/migrations")
    item = normalize_announcement({"announcementId": "1", "announcementTitle": "A", "secCode": "600000"})
    with connect(db) as conn:
        source_id = ensure_cninfo_source(conn)
        task_id = start_task(conn, source_id)
        assert save_announcement(conn, source_id, task_id, item) == "inserted"
        assert save_announcement(conn, source_id, task_id, item) == "duplicate"
        assert conn.execute("SELECT COUNT(*) FROM finance_articles").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM finance_raw_records").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM finance_article_stocks").fetchone()[0] == 1


def test_non_json_response_includes_diagnostics(monkeypatch):
    from types import SimpleNamespace
    import pytest
    from finance_collector.collectors.cninfo import CNInfoError

    client = CNInfoClient(min_interval=0, max_retries=0)
    response = SimpleNamespace(
        status_code=200,
        headers={"Content-Type": "text/html; charset=utf-8"},
        url="https://www.cninfo.com.cn/new/fulltextSearch/full",
        text="<html>upstream maintenance</html>",
        raise_for_status=lambda: None,
        json=lambda: (_ for _ in ()).throw(ValueError("invalid JSON")),
    )
    monkeypatch.setattr(client.session, "post", lambda *args, **kwargs: response)

    with pytest.raises(CNInfoError) as exc_info:
        client.fetch_page(1, 10, date(2026, 12, 1), date(2026, 12, 2))

    message = str(exc_info.value)
    assert "HTTP 200" in message
    assert "text/html" in message
    assert "upstream maintenance" in message
    assert "fulltextSearch/full" in message


def test_unexpected_json_schema_includes_response_metadata(monkeypatch):
    from types import SimpleNamespace
    import pytest
    from finance_collector.collectors.cninfo import CNInfoError

    client = CNInfoClient(min_interval=0, max_retries=0)
    response = SimpleNamespace(
        status_code=200,
        headers={"Content-Type": "application/json"},
        json=lambda: {"unexpected": []},
        raise_for_status=lambda: None,
    )
    monkeypatch.setattr(client.session, "post", lambda *args, **kwargs: response)

    with pytest.raises(CNInfoError, match="announcements list missing") as exc_info:
        client.fetch_page(1, 10, date(2026, 12, 1), date(2026, 12, 2))

    assert "HTTP 200" in str(exc_info.value)
    assert "dict" in str(exc_info.value)
