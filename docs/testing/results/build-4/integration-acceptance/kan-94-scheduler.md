# KAN-94 scheduler handoff

Run the reminder command once daily at **08:00 Asia/Ho_Chi_Minh**. Set the time
in the deployment scheduler so operators can change it independently of a
code release. A scheduler with a timezone setting uses `0 8 * * *` and
`Asia/Ho_Chi_Minh`. A UTC-only scheduler can use `0 1 * * *` for the proposed hour.
Use a one-shot job with the application's working directory, release and Python
environment. It should run independently of web servers and browser sessions.

| Environment variable | Value |
| --- | --- |
| `DATABASE_URL` | The same authorized application database used by the web process. For verification, use disposable SQLite or local PostgreSQL. |
| `PAYMENT_REMINDERS_APP_URL` | Public application base URL. Use HTTPS for deployment. |
| `PAYMENT_REMINDERS_SMTP_HOST`, `PAYMENT_REMINDERS_SMTP_FROM` | Provider hostname and authorized sender address. |
| `PAYMENT_REMINDERS_SMTP_SECURITY`, `PAYMENT_REMINDERS_SMTP_PORT` | `starttls` with default port `587`, or `ssl` with default port `465`. `plain` is available for local captures. |
| `PAYMENT_REMINDERS_SMTP_USERNAME`, `PAYMENT_REMINDERS_SMTP_PASSWORD` | Optional credential pair provided through the deployment secret store. |
| `PAYMENT_REMINDERS_SMTP_TIMEOUT` | SMTP timeout in seconds. Default `15`. |

After approval, apply `python -m flask --app app db upgrade` before enabling the
scheduler. Configure it to run this command.

```sh
python -m flask --app app send-payment-reminders
```

Direct stdout and the exit status to job monitoring. A healthy run exits zero
and reports accepted, skipped, rejected and uncertain digest counts. Rejected
and uncertain outcomes produce a nonzero exit. Verify a synthetic opt-in account
against the approved staging provider and check both the provider and intended
test inbox before enabling the production schedule.

Use a same-day retry after a confirmed SMTP rejection or connection failure
before submitting the message. A retry can claim `REJECTED` bills and will skip
`SENT`, `UNCERTAIN` and `CLAIMED` bills. A timeout after message submission or a
crash after acceptance may leave an `UNCERTAIN` or `CLAIMED` row. If SMTP succeeds
but the database finalization fails, the durable claim still prevents reuse on
that Vietnam date. Preserve the claim while reconciling the provider records.
A remaining `CLAIMED` row can represent a crash before submission, so an
ambiguous outcome can mean a missed reminder. Regular eligibility resumes on
the next Vietnam date. An opt-out committed before the worker's final read
prevents submission. SMTP may finish a message already in flight when a user
changes settings.

To pause delivery, disable the scheduled job. If rolling back application code,
keep the migrated schema in place so a future same-day retry can still
deduplicate completed or ambiguous work. See [local reproduction](reproduction.md).
