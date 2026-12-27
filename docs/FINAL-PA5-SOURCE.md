# Final PA5 source identity

This document records the initial final-source publication before the subsequent
README cleanup. The current setup instructions and accepted summary are in
[README.md](../README.md). Application and test inputs remain unchanged.

The application, migrations, dependency manifests, testing agents, coverage instrumentation and quality tools in this publication are byte-for-byte equivalent to tested commit `378927b605bb8c7b575890a374f57caa1e8836cb`.

The submitted source archive is `BudgetCompanion-Source-378927b.zip`, SHA-256 `0701ca477faceb5fa6895528b7442e579297de46667c1b56f4680f1bb6e4f445`. Its 232 exact Git source files are preserved unchanged. Distribution-only identity documents remain in that archive.

The original financial intelligence contributor commit `ee1b6dccc59fa2ed480dc98f567d1c1641cc4bce` is retained as an ancestor. The subsequent quality tools and PERF01 batching correction are applied from the tested integration. Internal workflow notes and private raw evidence remain outside the publication history; the original integration history remains preserved locally. Only documentation and private-evidence ignore rules differ from the tested tree.

Accepted evidence: 327 unit tests passed, unit statement coverage 82.60%; 247 Cypress cases passed; Python system statement coverage 85.35%; JavaScript system statement coverage 88.39%; functional coverage 31/38 (81.58%) of the full Vision and 31/31 of Build 4. Integrity checks: 80 passed with seven PostgreSQL-specific skips. PERF01 regression: 10 passed. The final benchmark recorded 320 successful main operations and 32 qualified recommendation generations.

Under the measured 1,000-expense, ten-user Dashboard workload, the integrated pre-correction candidate timed out on 20/20 requests at 30 seconds; the corrected candidate had zero timeouts, with median 6.446 seconds and p95 7.333 seconds. These are bounded local measurements, not production or unrestricted multiuser certification.

Known limits include PostgreSQL-specific checks not executed in the disposable SQLite environment; remaining large-history latency; forecast eligibility under the existing 30-day rule; timestamp-free stored feedback; and unverified external mail scheduling, final hosting, physical phones and additional browser engines. No new full-suite execution is claimed for this source-equivalent publication.
