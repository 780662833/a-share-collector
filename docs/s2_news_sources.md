# S2 P0: full-market news source validation

## Scope

S2 P0 evaluates two full-market rolling-news sources:
- CLS (财联社): macroeconomic, regulatory, market, industry and listed-company news.
- Eastmoney (东方财富): full-market fast news across macro, market, industry and listed-company topics.

This is not a per-security news-search contract. A prior probe of AKShare `stock_news_em(symbol=...)` returned unrelated-company and market-wide items, so that function is not accepted as a reliable security-specific source and is not the S2 Eastmoney adapter.

The observations below were made with AKShare 1.20.78 and direct read-only requests to the observed upstream interfaces. These are undocumented, non-versioned website interfaces, not official stability guarantees.

## CLS telegraph

### Observed adapter and response

AKShare function: `stock_news_global_cls(symbol="全部")`.

Observed endpoint: `https://www.cls.cn/v1/roll/get_roll_list`.

Observed request characteristics in AKShare 1.20.78:
- `last_time`: current Unix timestamp in seconds.
- `rn=20`: 20 records per response.
- `refresh_type=1`.
- `category=""`.
- AKShare signs the request; use the maintained library adapter rather than duplicating undocumented signing logic in project code unless a separately reviewed implementation is required.

Raw response record fields include `id`, `ctime`, `modified_time`, `title`, `content`, `level`, `stock_list`, and `shareurl`. The stable source-level identity candidate is `id`. Preserve `modified_time` to support later update detection. `stock_list` is optional and must not be required for a full-market news record.

AKShare converts `ctime` from Unix seconds using UTC and then converts to `Asia/Shanghai`; it subsequently splits the datetime into date and time columns. This conversion path was inspected in the installed AKShare source.

### Empirical observations

- Initial full-market call returned 20 records with parseable timestamps.
- Two immediate snapshots overlapped completely.
- A five-minute polling test observed one new item in the next 20-item window.
- A raw request with the baseline current-time cursor returned 20 records.
- A request using the oldest baseline `ctime - 1` returned 20 older records; baseline/older ID overlap was 0.
- A request using the newest baseline `ctime + 1` returned the same 20 baseline IDs; baseline/newer overlap was 20.

These results are evidence of an older-window query path, but do not yet establish the exact cursor boundary semantics or gap-free historical traversal. A sequential third batch using the oldest timestamp of the older batch minus one remains pending. Do not claim complete historical coverage until that test and any needed boundary checks pass.

### Proposed storage contract (not yet implemented)

- Source key: `CLS_TELEGRAPH`.
- Source record key: `id`.
- Source timestamp: retain raw `ctime` and `modified_time`; convert `ctime` to UTC for canonical storage after the source conversion is verified.
- Preserve title, content, level, optional stock associations, share URL, and raw payload only if the applicable rights and terms permit this.
- Treat repeated IDs as the same source record; do not deduplicate across sources solely by title/content.

## Eastmoney full-market fast news

### Observed adapter and response

AKShare function: `stock_news_global_em()`.

Observed endpoint: `https://np-weblist.eastmoney.com/comm/web/getFastNewsList`.

Observed request characteristics in AKShare 1.20.78:
- `client=web`
- `biz=web_724`
- `fastColumn=102`
- `pageSize=200`
- `sortEnd=""` for the first page
- `req_trace` is supplied by AKShare as a static value in the inspected version.

Response metadata under `data` includes `sortEnd`, `index`, `total`, `size`, and `fastNewsList`. Each observed news item includes `code`, `title`, `summary`, `showTime`, `realSort`, and optional stock/image metadata. AKShare builds the article URL as `https://finance.eastmoney.com/a/{code}.html`. The source-level identity candidate is `code` (or the resulting canonical article URL).

### Empirical observations

- Initial full-market call returned 200 records with parseable `showTime` values and article links.
- Two immediate snapshots overlapped completely.
- A five-minute polling test observed two new items in the next 200-item window.
- Two sequential read-only requests were made: the second request supplied the first response's `sortEnd`.
- Both responses returned 200 records and reported `index=1`, `size=200`, and `total=5000`.
- The two pages had zero overlapping `code` values; the second page contained 200 new records and its time range was older than the first page.
- The second response returned a different `sortEnd`, consistent with a moving historical cursor.

This validates one historical page transition using `sortEnd`; it does not establish unlimited history, completeness of the reported `total=5000`, or gap-free traversal over many pages. A third-page probe remains pending. The `index` field did not change in this test and must not be treated as the pagination control.

### Time-zone caveat

`showTime` was parseable as a datetime string, but the inspected AKShare code does not explicitly attach or convert a source time zone. A third-party implementation found in a public GitHub repository interprets the same format as China Standard Time, but that is not authoritative evidence from Eastmoney. Do not assume it is UTC or China Standard Time solely from its formatting or another collector's convention. Confirm the source time-zone semantics before canonical UTC conversion. Preserve the original string and mark the normalized timestamp as unverified until then.

### Proposed storage contract (not yet implemented)

- Source key: `EASTMONEY_NEWS`.
- Source record key: `code` / canonical article URL.
- Preserve `showTime` verbatim until its time-zone semantics are confirmed.
- Preserve title, summary, realSort, optional stock metadata, article URL, and raw payload only if the applicable rights and terms permit this.
- Do not merge distinct article codes merely because title/summary text matches.

## Terms and rights gate (reviewed 2026-12-13)

This is an engineering risk screen of the publicly available terms, not legal advice or a definitive legal opinion. A successful HTTP response and an open-source client library do not themselves grant permission to collect, retain, reproduce, or redistribute upstream content.

### Eastmoney

The official Eastmoney legal declaration states that site materials are protected by copyright and that copying, modifying, reposting, distributing, publishing, or otherwise disseminating site content requires prior written permission. It also prohibits interference with normal site operation and disproportionate system load. See:
- https://about.eastmoney.com/home/legal (sections IV, VIII and X).

The official user service agreement, effective/updated 2025-07-18, states that content supplied through its products/services is owned by Eastmoney or relevant rights holders and that use or derivative works require prior written permission. See:
- https://about.eastmoney.com/home/protocol (section VI).

The public legal documents do not specifically document or grant a license for the observed `getFastNewsList` endpoint, automated polling, historical pagination, or persistent storage of full news text. The current probe therefore does not establish permission for unattended collection or content retention.

### CLS

The official CLS user agreement describes a personal, non-transferable, non-exclusive software/service license and says rights not expressly granted remain reserved. In particular, section 8.2.4 restricts copying, modifying, or creating derivative works from client-server interaction data; section 8.2.6 restricts use through third-party software/plugins/systems not developed or authorized by CLS; section 8.2.8 restricts other actions not expressly authorized. See:
- https://image.cls.cn/html/privilege/agreement.html (sections 2.3, 8.2 and 9).

Those clauses create a material authorization question for automated collection through an AKShare adapter or direct requests. The observed endpoint's availability is not evidence that this use is authorized.

### Implementation decision

- Do not enable unattended production polling, bulk historical backfill, or persistent storage of full article text for either source until the relevant rights holder provides written authorization or the applicable terms clearly permit the intended use.
- Do not republish, redistribute, or expose collected article text in another product without the necessary rights.
- Keep current probes bounded and read-only; do not increase request frequency or add automated loops while authorization is unresolved.
- A limited technical prototype may be considered only after the intended use is checked against the applicable terms and any required permission is obtained.
- Record the permitted data fields, purpose, retention period, redistribution rights, rate limits, and contact/authorization evidence before production implementation.
- This rights gate is a blocker, not a routine checklist item to be silently assumed passed.

## Cross-source acceptance status

| Check | CLS | Eastmoney |
|---|---|---|
| Live response | Passed | Passed |
| Full-market coverage sample | Passed | Passed |
| Timestamp parseability | Passed | Passed |
| Short-interval repeated snapshot | Passed | Passed |
| Five-minute rolling increment sample | Passed | Passed |
| Source-level identity candidate | `id` present | `code` present |
| Historical traversal | Older-window behavior observed; sequential traversal pending | One `sortEnd` page transition passed; third page pending |
| Explicit source time-zone semantics | UTC epoch conversion path verified | Pending |
| Long-run completeness / gap-free capture | Not established | Not established |
| Intended automated use and content-retention rights | Authorization unresolved; production use blocked | Authorization unresolved; production use blocked |

## Operational cautions

- These observations are bounded samples, not a guarantee that no news is missed.
- Rolling windows can lose records if polling intervals are too long or a burst exceeds the returned window.
- Do not infer a safe polling interval from a single five-minute test. Confirm applicable terms, rate limits, and operational behavior before unattended scheduling.
- Keep requests bounded and sequential during validation; do not issue aggressive pagination loops.
- The source interfaces are undocumented and can change without notice.
- Copyright, storage, redistribution, and retention rights for full news text must be reviewed separately. A successful public HTTP response is not a license to republish content.
- This document records source validation only. No S2 news collector, scheduler, or database schema is implemented by this change.
