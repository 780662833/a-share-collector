# Data source register

| Code | Source | Data | Adapter | Initial state |
|---|---|---|---|---|
| CNINFO | cninfo.com.cn | Listed-company disclosures | HTTP website search | Implemented; live contract smoke test required |
| CLS_TELEGRAPH | CLS | Full-market flash news | AKShare `stock_news_global_cls` candidate | Live, rolling increment and initial historical-window probes passed; sequential history probe pending |
| EASTMONEY_NEWS | Eastmoney | Full-market fast news | AKShare `stock_news_global_em` candidate | Live, rolling increment and two-page `sortEnd` probe passed; further paging and time-zone checks pending |
| EASTMONEY_RESEARCH | Eastmoney | Research metadata | AKShare `stock_research_report_em` | Pending live probe |
| SZSE | szse.cn | Exchange disclosures/regulatory notices | Official web | Pending source-specific implementation |
| SSE | sse.com.cn | Exchange disclosures/regulatory notices | Official web | Pending source-specific implementation |
| CSRC | csrc.gov.cn | Regulatory policy/notices | Official web/RSS if available | Pending feed validation |
| GOV | gov.cn | Policy documents | Official web/RSS if available | Pending feed validation |
| NBS | stats.gov.cn | Macro statistics | Official web/data service | Pending interface validation |

## CNINFO

CNINFO is the first implemented source. The collector bootstraps its session with the disclosure search page at https://www.cninfo.com.cn/new/commonUrl/pageOfSearch?url=disclosure/list/search, then submits announcement queries with POST to https://www.cninfo.com.cn/new/hisAnnouncement/query. It queries both markets:
- Shenzhen: `column=szse`, `plate=sz`
- Shanghai: `column=sse`, `plate=sh`

The previous observed `/new/fulltextSearch/full` endpoint is not used by the current collector. The current bootstrap and query routes are undocumented website interfaces, not versioned public APIs; request parameters and response fields may change. Validate the live contract before unattended use. See docs/s1_cninfo.md for the source contract and validation details.

## S2 P0 news-source candidates

The S2 P0 scope is full-market financial news, not per-security news lookup. The AKShare function `stock_news_em(symbol=...)` was probed but is not accepted as a reliable per-security source because its results mixed unrelated companies and market/industry news. It is not the Eastmoney adapter selected for S2.

The full-market candidates and their observed contracts are recorded in docs/s2_news_sources.md. Their upstream interfaces are undocumented and may change; the current validation is empirical, not a claim of official API support or guaranteed completeness.

No source should be used beyond its applicable access rules, rate limits, copyright, and license/terms. AKShare is an open-source library over public sources, not a guarantee of a stable or officially supported upstream API. Research-report full-text downloads require separate authorization checks.
