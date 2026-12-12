# Defects and retests

| Initial finding | Resolution and retest |
| --- | --- |
| DEP-07 returned HTTP 400 in the first HTTP smoke run. The handcrafted form omitted the application's required Electricity, Rent and Water entries. | Updated the smoke data to supply all three mandatory bills, explicit category selection and a Food expense. All three strategies then conserved integer VND and retained the three bill allocations. DEP-07 and its downstream cases passed against the unchanged application. |
| The installed OpenSSL executable did not support the newer -addext switch. | Generated the disposable local certificate with an OpenSSL config extension section, including loopback subject alternative names. PostgreSQL and the smoke client verified TLS using the resulting test CA. |
| WSL had no installed distribution and Docker had no active local Linux engine. | Verified Linux dependency resolution and ran the same production WSGI object under Waitress with disposable HTTPS on Windows. Linux Gunicorn runtime execution remains an actual hosting check. |
| Recommendation Cypress requests timed out while the single-threaded fixture was waiting on an idle socket. | Added an idle read timeout in the disposable launcher and reran the unchanged fixture and pinned spec. All 36 passed. [Browser result](automated/recommendation-cypress.json) |
| The existing shared Cypress draft had three locale mismatches. | Prior evidence records 12/15 as written and three later passes in a disposable locale-adjusted copy. [PR #34 browser evidence](../team-acceptance-1210/kan97-review.md#browser-retest-and-repository-hygiene) |

[Local case results](smoke-test-results.csv) · [Startup verification](production-startup-verification.md)
