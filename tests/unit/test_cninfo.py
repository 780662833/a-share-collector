from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from finance_collector.collectors.cninfo import (
    CNINFO_MARKETS,
    CNINFO_QUERY_URL,
    CNINFO_SEARCH_PAGE_URL,
    CNInfoClient,
    CNInfoError,
    normalize_announcement,
)
from finance_collector.storage.database import initialize_database, connect
from finance_collector.storage.repository import ensure_cninfo_source, start_task, save_announcement


def _response(data=None, *, status=200, headers=None, text=""):
    def json():
        if isinstance(data, Exception):
            raise data
        return data

    return SimpleNamespace(
        status_code=status,
        headers=headers or {"Content-Type": "application/json;charset=UTF-8"},
        url=CNINFO_QUERY_URL,
        text=text,
        json=json,
        raise_for_status=lambda: None,
    )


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


def test_fetch_page_initializes_session_and_queries_both_markets(monkeypatch):
    client = CNInfoClient(min_interval=0, max_retries=0)
    get_calls = []
    post_calls = []

    def fake_get(url, **kwargs):
        get_calls.append((url, kwargs))
        return _response({})

    market_data = [
        {"announcements": [
            {"announcementId": "sz-1", "announcementTitle": "深市公告"},
            {"announcementId": "shared", "announcementTitle": "重复公告"},
        ], "totalpages": 3, "totalAnnouncement": 100},
        {"announcements": [
            {"announcementId": "sh-1", "announcementTitle": "沪市公告"},
            {"announcementId": "shared", "announcementTitle": "重复公告"},
        ], "totalpages": 2, "totalAnnouncement": 200},
    ]

    def fake_post(url, **kwargs):
        post_calls.append((url, kwargs))
        return _response(market_data[len(post_calls) - 1])

    monkeypatch.setattr(client.session, "get", fake_get)
    monkeypatch.setattr(client.session, "post", fake_post)

    result = client.fetch_page(1, 10, date(2026, 12, 12), date(2026, 12, 12))

    assert get_calls[0][0] == CNINFO_SEARCH_PAGE_URL
    assert len(post_calls) == 2
    assert [call[1]["data"]["column"] for call in post_calls] == [x[0] for x in CNINFO_MARKETS]
    assert [call[1]["data"]["plate"] for call in post_calls] == [x[1] for x in CNINFO_MARKETS]
    assert client.session.headers["X-Requested-With"] == "XMLHttpRequest"
    assert [x["announcementId"] for x in result["announcements"]] == ["sz-1", "shared", "sh-1"]
    assert result["totalpages"] == 3
    assert result["totalAnnouncement"] == 300


def test_session_initialized_only_once(monkeypatch):
    client = CNInfoClient(min_interval=0, max_retries=0)
    get_calls = []
    monkeypatch.setattr(client.session, "get", lambda *args, **kwargs: (get_calls.append(args[0]) or _response({})))
    responses = [
        {"announcements": [], "totalpages": 0},
        {"announcements": [], "totalpages": 0},
        {"announcements": [], "totalpages": 0},
        {"announcements": [], "totalpages": 0},
    ]
    monkeypatch.setattr(
        client.session,
        "post",
        lambda *args, **kwargs: _response(responses.pop(0)),
    )

    client.fetch_page(1, 10, date(2026, 12, 12), date(2026, 12, 12))
    client.fetch_page(1, 10, date(2026, 12, 12), date(2026, 12, 12))
    assert get_calls == [CNINFO_SEARCH_PAGE_URL]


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
    client = CNInfoClient(min_interval=0, max_retries=0)
    monkeypatch.setattr(client.session, "get", lambda *args, **kwargs: _response({}))
    monkeypatch.setattr(
        client.session,
        "post",
        lambda *args, **kwargs: _response(
            ValueError("invalid JSON"),
            headers={"Content-Type": "text/html; charset=utf-8"},
            text="<html>upstream maintenance</html>",
        ),
    )

    with pytest.raises(CNInfoError) as exc_info:
        client.fetch_page(1, 10, date(2026, 12, 1), date(2026, 12, 2))

    message = str(exc_info.value)
    assert "HTTP 200" in message
    assert "text/html" in message
    assert "upstream maintenance" in message
    assert "hisAnnouncement/query" in message


def test_unexpected_json_schema_includes_response_metadata(monkeypatch):
    client = CNInfoClient(min_interval=0, max_retries=0)
    monkeypatch.setattr(client.session, "get", lambda *args, **kwargs: _response({}))
    monkeypatch.setattr(
        client.session,
        "post",
        lambda *args, **kwargs: _response({"unexpected": []}),
    )

    with pytest.raises(CNInfoError, match="announcements list missing") as exc_info:
        client.fetch_page(1, 10, date(2026, 12, 1), date(2026, 12, 2))

    assert "HTTP 200" in str(exc_info.value)
    assert "dict" in str(exc_info.value)
