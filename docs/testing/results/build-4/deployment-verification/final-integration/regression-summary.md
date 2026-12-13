# Candidate regression and readiness · 13 December 2026

| Gate | Actual result |
| --- | --- |
| Full isolated SQLite | 863 passed, 0 failed, 0 errors, 7 skipped. |
| Collected test IDs | 870 total. All 863 baseline IDs from `d052f26` retained, seven added and zero removed. |
| Affected disposable loopback PostgreSQL 17.12 | 464 passed, 0 failed, 0 errors, 0 skipped. |
| Independent focused PostgreSQL retest | 5 passed, 0 failed, 0 errors, 0 skipped. Includes BP-39 handoff, KAN-98 History scope and order, owned batch totals and the English empty state. |
| Dashboard component in SQLite | 51 passed, 0 failed, 0 errors, 0 skipped. |
| Recommendation component in SQLite | 187 passed, 0 failed, 0 errors, 0 skipped. |
| Recommendation Cypress 16.5.0 / Edge 159.0.4402.55 | 36/36 passed, 0 failed, 0 pending, 0 skipped. The existing Vietnamese assertions select Vietnamese explicitly. The later History scroll-wrapper follow-up did not touch the Recommendation presentation, rules or fixture paths exercised by this suite. All scenarios retain their financial snapshot assertions. |
| Targeted Playwright | Budget and Dashboard/Workspace each passed all 16 EN/VI combinations. Budget Draft and the Recommendations Workspace link and heading passed in both languages. |

[Machine-readable counts](automated/regression-results.json) · [New test IDs](automated/test-id-retention.json) · [Cypress results](automated/recommendation-cypress.json) · [Cross-module detail](cross-module-retest-results.csv)

A pre-final PostgreSQL attempt recorded 462 passes, one failure from the old Vietnamese-default assertion and one loopback connection timeout during fixture setup. The exact-source run above uses the final English empty-state assertion and new disposable schemas. [Preserved pre-final result](automated/pre-final-postgres.json)

The earlier KAN-94 evidence at `d052f26` remains separately available. It retains 856 passing SQLite tests and seven skips, earlier PostgreSQL verification, 18/18 local production smoke, live Supabase verification, and the hosted result of 16/18 plus two focused passes. [Historical regression](../staging-handoff-verification.md) · [Hosted evidence](../hosted-staging/README.md) · [Live staging database](../live-supabase-staging/README.md)

## KAN-94 weighted readiness

The historical deployed revision retains its **93%** score. The new source requires independent hosted acceptance. Its current planning score is **73%**.

| Deliverable | Weight | Earned | Gate |
| --- | ---: | ---: | --- |
| Integrated Build 4 | 25 | 25 | KAN-99 fixes and the reviewed KAN-98 contribution verified locally. |
| PostgreSQL and migration readiness | 15 | 15 | Live staging schema and verified grants carry forward. Production migration files are identical. |
| Deployment configuration | 15 | 15 | WSGI, Gunicorn, dependency pins and Render configuration carry forward. |
| Application hosting | 15 | 8 | Existing Render staging service is operational. Candidate revision awaits approved deployment. |
| Deployed smoke testing | 15 | 0 | Complete 18-case acceptance and targeted retesting must run on the candidate SHA. |
| Email delivery and scheduler | 10 | 5 | Previously mocked delivery and deduplication. External SMTP and recurring jobs require approval. |
| Release and deployment evidence | 5 | 5 | Review package, original evidence, redeployment procedure and release drafts prepared. |

The candidate is prepared for approved staging verification. The final release link awaits publication approval, candidate-hosted smoke and a decision on remaining dynamic localization scope. [Redeployment](render-redeployment.md) · [Release scope](release-scope-decisions.md)
