# PA5 revision notes

| Official artifact | Proposed PA5 revision |
| --- | --- |
| Vision Document | Retain F33 MUST and F38 SHOULD. Add scheduled opt-in email as the approved Build 4 extension. Clarify the confirmed Vietnam window and the Dashboard comparison and funding presentation criteria. |
| Use-Case Specification | Retain UC07 and UC31. For UC07 add the separate email checkbox, disabled default, per-account persistence and saved locale. For UC31 document the selected owned period, inclusive D+0–D+3, legacy dated unpaid status and directly linked Expense action. Add the scheduled extension flow, external SMTP interaction and cancellation by opt-out. |
| SAD | Document the Flask CLI, externally scheduled one-shot process, reuse of the Expense ownership and eligibility query, SMTP configuration, local-date claim uniqueness and the ambiguity boundary between SMTP and the database. |
| C4 diagrams | At context level show the email provider interacting with Budget Companion. At container level show the external scheduler invoking the CLI, the CLI calling SMTP and the shared database holding the ledger. At component level show Account preferences, Expense eligibility, digest composition and SMTP transport. |
| Test Plan | Add ER-01–ER-17, concurrent claims, eligibility and opted-in rechecks, failure recovery, migration preservation and the deployment provider verification gate. List mocked transport, loopback SMTP, local PostgreSQL and external-provider verification as separate methods. |
| Test Cases and System Test Report | Carry forward PA4 case IDs and historical results. Add the ER cases and link the actual regression logs, migration logs, Account Settings captures, messages and defect retests. Record provider inbox verification in the KAN-94 report when executed. |

Use the [approved decisions](business-decisions.md), [component flow](../../../../architecture/components/kan92-payment-reminders.md)
and [case results](test-results.csv) when editing the PA5 copies. Retain PA4 artifacts as submitted.
