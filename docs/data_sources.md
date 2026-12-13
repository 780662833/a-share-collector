# Data source register

| Code | Source | Data | Adapter | Initial state |
|---|---|---|---|---|
| CNINFO | cninfo.com.cn | Listed-company disclosures | HTTP website search | Implemented; live contract smoke test required |
| EASTMONEY_NEWS | Eastmoney | News | AKShare stock_news_em | Pending live probe |
| EASTMONEY_RESEARCH | Eastmoney | Research metadata | AKShare stock_research_report_em | Pending live probe |
| CLS_TELEGRAPH | CLS | Flash news | AKShare adapter candidate | Pending live probe |
| SZSE | szse.cn | Exchange disclosures/regulatory notices | Official web | Pending source-specific implementation |
| SSE | sse.com.cn | Exchange disclosures/regulatory notices | Official web | Pending source-specific implementation |
| CSRC | csrc.gov.cn | Regulatory policy/notices | Official web/RSS if available | Pending feed validation |
| GOV | gov.cn | Policy documents | Official web/RSS if available | Pending feed validation |
| NBS | stats.gov.cn | Macro statistics | Official web/data service | Pending interface validation |

CNINFO is the first implemented source. The collector bootstraps its session with the disclosure search page at https://www.cninfo.com.cn/new/commonUrl/pageOfSearch?url=disclosure/list/search, then submits announcement queries with POST to https://www.cninfo.com.cn/new/hisAnnouncement/query. It queries both markets:
- Shenzhen: `column=szse`, `plate=sz`
- Shanghai: `column=sse`, `plate=sh`

The previous observed `/new/fulltextSearch/full` endpoint is not used by the current collector. The current bootstrap and query routes are undocumented website interfaces, not versioned public APIs; request parameters and response fields may change. Validate the live contract before unattended use. See docs/s1_cninfo.md for the source contract and validation details.

No source should be used beyond its applicable access rules, rate limits, copyright, and license/terms. AKShare is an open-source library over public sources, not a guarantee of a stable or officially supported upstream API. Research-report full-text downloads require separate authorization checks.
