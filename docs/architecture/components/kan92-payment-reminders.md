# KAN-92 payment reminders

- **Account Settings** saves three independent preference values for the session owner. Dashboard reminders default to enabled, and email defaults to disabled. The language shown when notification settings are saved becomes the email locale. The fallback for an absent or unsupported locale is English.
- **Expense Planning** owns the canonical reminder query. It reads dated tasks from confirmed schedules tied to owned periods and applies the inclusive Vietnam D+0–D+3 window. A legacy null status on a dated task remains eligible. Recurring and one-off bills use the same query.
- **Dashboard** applies the selected owned period and clips the date window to its boundaries. The email command has no selected period and includes eligible bills from all owned periods. It uses the same query and planned amounts from the task's current limit.
- **Scheduled delivery** runs outside Flask's web process. The Flask CLI loads active opted-in accounts, claims their eligible tasks in a database transaction, refreshes the current email address and opt-in, and rechecks each bill and the local date before sending. Each digest addresses one account and contains only that account's claimed bills.
- **SMTP** uses the Python standard library with certificate-verified STARTTLS or implicit TLS. The command logs an aggregate of digest outcomes. Delivery storage keeps task IDs, Vietnam reminder dates, claim timestamps and states. The recipient, message body and transport errors are absent from delivery storage and CLI output.

```mermaid
sequenceDiagram
    participant Timer as Deployment scheduler
    participant CLI as Flask reminder command
    participant DB as Budget Companion database
    participant SMTP as SMTP provider
    Timer->>CLI: Run once each Vietnam morning
    CLI->>DB: Read opted-in users and eligible scheduled tasks
    CLI->>DB: Commit bill and local-date claims atomically
    CLI->>DB: Refresh preferences, registered address and eligible bills
    CLI->>SMTP: Submit one localized digest per eligible owner
    SMTP-->>CLI: Accept, reject or lose acknowledgment
    CLI->>DB: Persist SENT, REJECTED or UNCERTAIN
```

The composite key `(task_id, reminder_date)` serializes workers for a bill and
day. Only a definite `REJECTED` outcome can be reclaimed that day. `CLAIMED`
remains in place after a worker crash or failed state update, and `UNCERTAIN`
holds when SMTP acceptance is ambiguous. This preserves at-most-once attempts
for ambiguous outcomes at the cost of a potentially missed reminder. An SMTP
acceptance means the provider accepted responsibility for the message. It does
not verify delivery to an inbox. See the [operator runbook](../../testing/results/build-4/integration-acceptance/kan-94-scheduler.md).
