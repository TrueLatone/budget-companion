# KAN94-F05 Expense Schedule latency

The current Render deployment is `9fa488a0df27a4a29197ba7397dc45033dcfafff`. A single controlled synthetic fixture generated and confirmed a plan. Two sequential, authenticated day-view schedule reads returned 200 in **17.594 s** and **16.219 s**. The first app and database health responses took **0.375 s** and **1.984 s**, both HTTP 200. This run observed a warm origin. The dedicated measurement allowed one 40-second observation per request so it could capture a late response. The original smoke remains at 20 seconds and retains its historical timeout. [Deployed baseline measurements](automated/hosted-deployed-baseline.jsonl) · [Original hosted timeout](../hosted-staging/render-validation-timeout.txt)

The old day-view handler issued an ownership query for each task, loaded linked records per task, and repeated task lookups for entries already summarized. Controlled loopback PostgreSQL 17.12 reproduced statement growth with the same rendering path. The candidate fetches owner-scoped tasks and linked records in batches and only loads additional covering tasks missing from the existing summary. Existing category, owner, month and transaction-date checks remain in place, along with sorting by expense date and ID. The write path continues to do locked single-resource refreshes.

| Tasks | Statements before | Statements after | Local SQL seconds before / after |
| --- | ---: | ---: | ---: |
| 34 | 193 | 49 | 0.3270 / 0.1478 |
| 22 | 145 | 49 | 0.2237 / 0.1402 |
| 9 | 93 | 49 | 0.1805 / 0.1819 |

These measurements isolate repeated database round trips as an application-side contributor. They do not quantify Render worker load, hosted network time, Supabase execution time or template computation on Render. The candidate has no hosted timings yet. After an approved redeploy, repeat two sequential schedule reads on one similar synthetic fixture and preserve the original 20-second acceptance timeout. Investigate any repeated breach using the new request timeline and provider logs. [Before profile](automated/loopback-postgres-profile-before.json) · [After profile](automated/loopback-postgres-profile-after.json)
