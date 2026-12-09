# KAN-95 and KAN-97 team handoff

Use the team’s authorized PostgreSQL test environment at revision
`19a01e000005`. Establish network connectivity and confirm the database target,
TLS settings and API exposure before applying Alembic. Obtain the connection
URI, password and project CA from the project owner through the team's secret
store or approved private credential channel. Keep them out of Git and Jira.
[Setup and verification](reproduction.md)

The Session pooler works over IPv4 with `verify-full` and the official CA.
The authorized Supabase database currently has no Alembic revision. Before
sharing it for KAN-95 or KAN-97, turn off automatic new-table exposure in the
test project, rerun the KAN-93 access check, and apply migrations only after
the preflight passes. The team handoff target remains `19a01e000005`.
[Live access check](automated/supabase-session/preflight-access-review/report.json)

- **KAN-95** Use unique `kan95-<run-id>` synthetic accounts and check plan floors, integer-VND conservation, savings, prior-month copying and confirmation constraints.
- **KAN-97** Use unique `kan97-<run-id>` synthetic accounts and independent PostgreSQL sessions for replay, edit/delete consistency, rollback and concurrent check-ins.

Record dataset owners, run IDs and dates. Scope reads, writes, and cleanup to
the current run's synthetic accounts. Use disposable databases for downgrade,
incompatible revisions or destructive reset exercises. The KAN-93 harness
requires an empty test dataset before the first synthetic run.
