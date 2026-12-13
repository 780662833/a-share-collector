from __future__ import annotations
from dataclasses import dataclass
from datetime import date, datetime, timezone
import hashlib, time
from typing import Any, Iterator
from urllib.parse import urljoin
import requests

CNINFO_SEARCH_URL = "https://www.cninfo.com.cn/new/fulltextSearch/full"
CNINFO_PDF_BASE = "https://static.cninfo.com.cn/"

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
    return Announcement(str(announcement_id) if announcement_id is not None else None,
        title, stock_code, published_at, pdf_url or "https://www.cninfo.com.cn/new/fulltextSearch",
        pdf_url, digest, item)

class CNInfoClient:
    """Rate-limited client for CNINFO's undocumented public website search endpoint."""
    def __init__(self, timeout=30, max_retries=3, min_interval=1.0, user_agent="A-Share-Finance-Collector/0.1"):
        self.timeout, self.max_retries = timeout, max(0, max_retries)
        self.min_interval = max(0.0, min_interval)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Origin": "https://www.cninfo.com.cn", "Referer": "https://www.cninfo.com.cn/new/fulltextSearch"})
        self._last_request = 0.0

    def fetch_page(self, page: int, page_size: int, start_date: date, end_date: date, stock_code=None):
        if start_date > end_date:
            raise ValueError("start_date must be <= end_date")
        payload = {"pageNum": str(page), "pageSize": str(page_size), "column": "", "tabName": "fulltext",
            "plate": "", "stock": stock_code or "", "searchkey": "", "secid": "", "category": "", "trade": "",
            "seDate": f"{start_date:%Y-%m-%d}~{end_date:%Y-%m-%d}", "sortName": "", "sortType": "", "isHLtitle": "true"}
        for attempt in range(self.max_retries + 1):
            wait = self.min_interval - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            try:
                response = self.session.post(CNINFO_SEARCH_URL, data=payload, timeout=self.timeout)
                self._last_request = time.monotonic()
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
                    final_url = getattr(response, "url", CNINFO_SEARCH_URL)
                    body = " ".join((getattr(response, "text", "") or "").split())[:240]
                    raise CNInfoError(
                        "CNINFO returned non-JSON response "
                        f"(HTTP {response.status_code}, content-type={content_type!r}, "
                        f"url={final_url!r}, body_preview={body!r})"
                    ) from exc
                if not isinstance(data, dict) or not isinstance(data.get("announcements"), list):
                    content_type = response.headers.get("Content-Type", "unknown")
                    raise CNInfoError(
                        "CNINFO response schema changed: announcements list missing "
                        f"(HTTP {response.status_code}, content-type={content_type!r}, "
                        f"top_level_type={type(data).__name__})"
                    )
                return data
            except CNInfoError:
                raise
            except requests.RequestException as exc:
                if attempt >= self.max_retries:
                    raise CNInfoError(str(exc)) from exc
                time.sleep(min(2 ** attempt, 15))
        raise CNInfoError("CNINFO request failed")

    def iter_announcements(self, start_date: date, end_date: date, page_size=30, max_pages=None, stock_code=None) -> Iterator[Announcement]:
        page = 1
        while max_pages is None or page <= max_pages:
            data = self.fetch_page(page, page_size, start_date, end_date, stock_code)
            records = data["announcements"]
            if not records:
                break
            for record in records:
                if isinstance(record, dict):
                    yield normalize_announcement(record)
            total = data.get("totalpages") or data.get("totalPages")
            if total is not None and page >= int(total):
                break
            if len(records) < page_size:
                break
            page += 1
