from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
import hashlib
import time
from typing import Any, Iterator
from urllib.parse import urljoin

import requests


CNINFO_SEARCH_PAGE_URL = "https://www.cninfo.com.cn/new/commonUrl/pageOfSearch?url=disclosure/list/search"
CNINFO_QUERY_URL = "https://www.cninfo.com.cn/new/hisAnnouncement/query"
CNINFO_PDF_BASE = "https://static.cninfo.com.cn/"
CNINFO_MARKETS = (("szse", "sz"), ("sse", "sh"))


class CNInfoError(RuntimeError):
    """CNINFO request or response-contract error."""


@dataclass(frozen=True)
class Announcement:
    source_item_id: str | None
    title: str
    stock_code: str | None
    published_at: str | None
    original_url: str
    document_url: str | None
    content_hash: str
    raw: dict[str, Any]


def _published_at(value: Any) -> str | None:
    if value in (None, ""):
        return None
    try:
        number = int(value)
        if number > 10_000_000_000:
            dt = datetime.fromtimestamp(number / 1000, tz=timezone.utc)
        elif number > 1_000_000_000:
            dt = datetime.fromtimestamp(number, tz=timezone.utc)
        else:
            raise ValueError
        return dt.isoformat(timespec="seconds")
    except (TypeError, ValueError, OverflowError):
        text = str(value).strip().replace("/", "-")
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc).isoformat(timespec="seconds")
            except ValueError:
                pass
    return None


def normalize_announcement(item: dict[str, Any]) -> Announcement:
    title = str(item.get("announcementTitle") or item.get("title") or "").strip()
    if not title:
        raise CNInfoError("CNINFO record is missing announcementTitle")
    adjunct = str(item.get("adjunctUrl") or "").strip()
    pdf_url = urljoin(CNINFO_PDF_BASE, adjunct) if adjunct else None
    announcement_id = item.get("announcementId")
    stock_code = str(item.get("secCode") or "").strip() or None
    published_at = _published_at(item.get("announcementTime") or item.get("publishTime"))
    identity = str(announcement_id or pdf_url or item.get("orgId") or title)
    digest = hashlib.sha256((identity + "|" + title).encode("utf-8")).hexdigest()
    return Announcement(
        str(announcement_id) if announcement_id is not None else None,
        title,
        stock_code,
        published_at,
        pdf_url or "https://www.cninfo.com.cn/new/hisAnnouncement/query",
        pdf_url,
        digest,
        item,
    )


class CNInfoClient:
    """Rate-limited client for CNINFO's undocumented announcement website endpoint."""

    def __init__(
        self,
        timeout=30,
        max_retries=3,
        min_interval=1.0,
        user_agent="A-Share-Finance-Collector/0.1",
    ):
        self.timeout, self.max_retries = timeout, max(0, max_retries)
        self.min_interval = max(0.0, min_interval)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": user_agent,
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        })
        self._last_request = 0.0
        self._session_initialized = False

    def _wait_for_request_slot(self) -> None:
        wait = self.min_interval - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)

    def _request(self, method: str, url: str, **kwargs):
        self._wait_for_request_slot()
        response = getattr(self.session, method)(url, timeout=self.timeout, **kwargs)
        self._last_request = time.monotonic()
        return response

    def _initialize_session(self) -> None:
        if self._session_initialized:
            return
        try:
            response = self._request("get", CNINFO_SEARCH_PAGE_URL)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise CNInfoError(f"CNINFO search-page initialization failed: {exc}") from exc
        self.session.headers.update({
            "Origin": "https://www.cninfo.com.cn",
            "Referer": CNINFO_SEARCH_PAGE_URL,
            "X-Requested-With": "XMLHttpRequest",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        })
        self._session_initialized = True

    def _fetch_market_page(
        self,
        page: int,
        page_size: int,
        start_date: date,
        end_date: date,
        column: str,
        plate: str,
        stock_code: str | None,
    ) -> dict[str, Any]:
        payload = {
            "pageNum": str(page),
            "pageSize": str(page_size),
            "tabName": "fulltext",
            "column": column,
            "plate": plate,
            "category": "",
            "stock": stock_code or "",
            "searchkey": "",
            "secid": "",
            "trade": "",
            "seDate": f"{start_date:%Y-%m-%d}~{end_date:%Y-%m-%d}",
            "isHLtitle": "true",
        }
        for attempt in range(self.max_retries + 1):
            try:
                response = self._request("post", CNINFO_QUERY_URL, data=payload)
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt < self.max_retries:
                        retry = response.headers.get("Retry-After")
                        try:
                            delay = min(float(retry), 60.0) if retry else min(2 ** attempt, 15)
                        except ValueError:
                            delay = min(2 ** attempt, 15)
                        time.sleep(max(0.0, delay))
                        continue
                if response.status_code == 403:
                    raise CNInfoError("CNINFO returned HTTP 403; stop and check access rules")
                response.raise_for_status()
                try:
                    data = response.json()
                except ValueError as exc:
                    content_type = response.headers.get("Content-Type", "unknown")
                    body = " ".join((getattr(response, "text", "") or "").split())[:240]
                    raise CNInfoError(
                        "CNINFO returned non-JSON response "
                        f"(HTTP {response.status_code}, content-type={content_type!r}, "
                        f"url={getattr(response, 'url', CNINFO_QUERY_URL)!r}, "
                        f"body_preview={body!r}, market={column})"
                    ) from exc
                if not isinstance(data, dict) or not isinstance(data.get("announcements"), list):
                    content_type = response.headers.get("Content-Type", "unknown")
                    raise CNInfoError(
                        "CNINFO response schema changed: announcements list missing "
                        f"(HTTP {response.status_code}, content-type={content_type!r}, "
                        f"top_level_type={type(data).__name__}, market={column})"
                    )
                return data
            except CNInfoError:
                raise
            except requests.RequestException as exc:
                if attempt >= self.max_retries:
                    raise CNInfoError(str(exc)) from exc
                time.sleep(min(2 ** attempt, 15))
        raise CNInfoError(f"CNINFO request failed for market {column}")

    def fetch_page(
        self,
        page: int,
        page_size: int,
        start_date: date,
        end_date: date,
        stock_code=None,
    ) -> dict[str, Any]:
        if start_date > end_date:
            raise ValueError("start_date must be <= end_date")
        self._initialize_session()

        market_results = [
            self._fetch_market_page(
                page, page_size, start_date, end_date, column, plate, stock_code
            )
            for column, plate in CNINFO_MARKETS
        ]

        announcements: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for result in market_results:
            for item in result["announcements"]:
                if not isinstance(item, dict):
                    continue
                identity = str(
                    item.get("announcementId")
                    or item.get("adjunctUrl")
                    or (item.get("secCode"), item.get("announcementTitle"), item.get("announcementTime"))
                )
                if identity not in seen_ids:
                    seen_ids.add(identity)
                    announcements.append(item)

        total_pages = max(
            (int(result.get("totalpages") or result.get("totalPages") or 0)
             for result in market_results),
            default=0,
        )
        total_records = sum(
            int(result.get("totalAnnouncement") or result.get("totalRecordNum") or 0)
            for result in market_results
        )
        return {
            "announcements": announcements,
            "totalpages": total_pages,
            "totalAnnouncement": total_records,
            "hasMore": any(bool(result.get("hasMore")) for result in market_results),
        }

    def iter_announcements(
        self,
        start_date: date,
        end_date: date,
        page_size=30,
        max_pages=None,
        stock_code=None,
    ) -> Iterator[Announcement]:
        page = 1
        while max_pages is None or page <= max_pages:
            data = self.fetch_page(page, page_size, start_date, end_date, stock_code)
            records = data["announcements"]
            if not records:
                break
            for record in records:
                yield normalize_announcement(record)
            total = data.get("totalpages")
            if total is not None and int(total) > 0:
                if page >= int(total):
                    break
            elif len(records) < page_size:
                break
            page += 1
