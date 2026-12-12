# Production startup verification

The production Flask object exported by wsgi:app ran under Waitress 3.0.2 on Windows behind a disposable loopback TLS proxy. PostgreSQL 17.12 required certificate and SAN verification in the same disposable rehearsal. The production dependency resolution also succeeded for Linux x86-64. Gunicorn was not launched because the test host had no Linux distro or working Docker daemon; the provider-side Gunicorn boot is pending.

| Check | Observed result |
| --- | --- |
| Dependencies | A clean CPython 3.12.12 install of requirements-production.txt started wsgi:app and verified database readiness without pytest. Linux resolution succeeded for the production dependency file, including Gunicorn 27.0.1. |
| Configuration failures | 14 added regression nodes exercised missing secrets and invalid production DSNs, TLS CA requirements, host allowlist, dotenv isolation, debug override and sanitized database errors. |
| Startup and ingress | The loaded WSGI object reported debug false. Liveness, database readiness, public landing content and local CSS/JS responded successfully over verified HTTPS. |
| Cookies and CSRF | Real login returned Secure, HttpOnly and SameSite=Lax. A foreign referrer and missing CSRF returned 400. The local HTTP development entry point kept its development cookie policy. |
| Restart | Waitress exited cleanly and a new process became ready. The same signed session could still read the persisted 20,001 VND ledger. |
| Connection recovery | The real readiness request recovered after the rehearsal database backends were terminated. The CA hostname mismatch probe rejected the connection. |
| Browser | Playwright 1.66.0 and Edge 158 displayed Dashboard, Budget, Expenses and Recommendations at mobile and desktop sizes through the real HTTPS and WSGI entry point. |

[Startup and recovery evidence](automated/startup.txt) · [Smoke outcomes](smoke-test-results.csv) · [Desktop capture](evidence/dashboard-desktop.png) · [Mobile capture](evidence/dashboard-mobile.png)
