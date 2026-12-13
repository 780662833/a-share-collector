# Data source register

| Code | Source | Data | Adapter | Initial state |
|---|---|---|---|---|
| CNINFO | cninfo.com.cn | Listed-company disclosures | HTTP | Pending contract validation |
| EASTMONEY_NEWS | Eastmoney | News | AKShare `stock_news_em` | Pending live probe |
| EASTMONEY_RESEARCH | Eastmoney | Research metadata | AKShare `stock_research_report_em` | Pending live probe |
| CLS_TELEGRAPH | CLS | Flash news | AKShare adapter candidate | Pending live probe |
| SZSE | szse.cn | Exchange disclosures/regulatory notices | Official web | Pending source-specific implementation |
| SSE | sse.com.cn | Exchange disclosures/regulatory notices | Official web | Pending source-specific implementation |
| CSRC | csrc.gov.cn | Regulatory policy/notices | Official web/RSS if available | Pending feed validation |
| GOV | gov.cn | Policy documents | Official web/RSS if available | Pending feed validation |
| NBS | stats.gov.cn | Macro statistics | Official web/data service | Pending interface validation |

No source is enabled by default. A source is enabled only after a live contract test verifies endpoint, fields, timestamps, pagination, rate limits, and applicable usage terms. AKShare is an open-source library over public sources, not a guarantee of a stable or officially supported upstream API.
