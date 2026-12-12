# Scheduler verification

The approved design runs one command per scheduled invocation, using the same verified application revision and runtime DSN as the web service.

~~~sh
python -m flask --app wsgi:app send-payment-reminders
~~~

Configure 08:00 Asia/Ho_Chi_Minh daily or 01:00 UTC with cron `0 1 * * *`. The app calculates the Vietnam calendar date. Set PAYMENT_REMINDERS_APP_URL to the approved public HTTPS base origin. Set PAYMENT_REMINDERS_SMTP_HOST, PAYMENT_REMINDERS_SMTP_FROM, PAYMENT_REMINDERS_SMTP_PORT, PAYMENT_REMINDERS_SMTP_SECURITY, PAYMENT_REMINDERS_SMTP_USERNAME, PAYMENT_REMINDERS_SMTP_PASSWORD and PAYMENT_REMINDERS_SMTP_TIMEOUT in the approved job runtime. Verify provider sender/domain ownership and authenticated TLS with the selected SMTP endpoint. Standard options are STARTTLS on 587 or implicit TLS on 465; plain SMTP is for a disposable local transport.

The production WSGI configuration and local PostgreSQL runtime role ran the one-shot command with mocked transport. The first run accepted one opted-in message and wrote a durable SENT ledger row. The repeat accepted zero. Both exited zero and the transport was invoked once. The full PostgreSQL selection also exercised existing rejection, uncertain-delivery, locale, preference and same-day retry regressions. [Mocked CLI evidence](automated/smtp.txt) · [Previous integration details](../integration-acceptance/kan-94-scheduler.md)

For operation, monitor exit status and aggregate accepted, skipped, rejected and uncertain counts. Confirmed rejections and pre-submission failures can be retried the same Vietnam day. Preserve SENT, UNCERTAIN and CLAIMED records and reconcile ambiguity against the provider before any intervention. Disable or pause the separate job to stop future runs; application workers never schedule it.

External verification requires approved egress, provider, sender and synthetic inbox. Before the first authorized one-shot run, verify that the approved synthetic account is the only eligible opted-in recipient on the staging database. The command scans all eligible opt-ins. Check the inbox and provider outcome before asking for recurring activation approval. Render Free web and Railway Free cannot host this SMTP schedule as configured. A separately approved SMTP-capable Linux runner can execute the same pinned release and job while the app remains on the free demo host. [Provider limitations](hosting-evaluation.md)
