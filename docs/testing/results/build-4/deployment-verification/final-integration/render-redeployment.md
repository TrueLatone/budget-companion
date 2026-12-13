# Manual Render verification for Build 4 Beta

The local source commit is `41b025104f15269db11de98b5cab0259e83cbc76` (tree `456c15ee3058e67dc3a29bd3880a1d79e8d2a224`). The final evidence commit uses these same production files. Render currently serves `9fa488a0df27a4a29197ba7397dc45033dcfafff`. Budget Planning, Recommendation and Expense files differ. Migrations, dependency pins, WSGI, Render and Gunicorn configuration, and the existing smoke runner are identical. [Production comparison](automated/production-source-diff.txt)

1. After approval, publish the reviewed candidate tip to the existing KAN-94 branch and review PR #35. Record the exact approved SHA. Keep Render auto-deploy off.
2. Use **Manual Deploy → Deploy a specific commit** for the approved SHA. Collect sanitized build and Gunicorn logs. Keep the existing `bc_runtime` staging URI, CA Secret File, trusted hostname and `/api/health/database` gate. The staging schema is already at `19a01e000005`.
3. Run all 18 hosted cases against the approved HTTPS origin with fresh synthetic accounts. At DEP-15 wait for the same SHA to show Live and for the previous Gunicorn master to exit. Verify the same session and ledger. DEP-18 uses the unchanged runner deadline and checks both HTTP 400 responses and the unchanged ledger.
4. Repeat the 320 through 1440 px EN/VI Budget checks, exact 5 quadrillion VND amount and Draft/Confirmed labels. Open Recommendations from Workspace in both languages and verify headings, controls, history and errors.
5. Verify KAN-98 History date-range and whole-task totals with two dated purchases. Check newest-first ordering and Dashboard reconciliation. Measure two sequential warmed Expense Schedule reads, preserving the 20-second smoke gate and capturing health and any provider events.
6. Save final hosted evidence separately. Preserve the original run at 16/18 with two passing focused retests.

~~~powershell
$RenderUrl = 'https://budget-companion.onrender.com'
$DeployedSha = Read-Host 'Exact approved SHA marked Live in Render'
$RunFolder = "instance/kan94-staging/build4-beta-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
python tools/deployment/smoke.py --base-url $RenderUrl --revision $DeployedSha --environment staging --cold-start-timeout 180 --results "$RunFolder/smoke.csv" --browser --screenshots "$RunFolder/screenshots" --manual-restart
~~~

Render Free has an idle wake-up delay, ephemeral filesystem, restricted SMTP egress and no shell or pre-deploy command. Cron is separately billed. Keep external SMTP and recurring jobs gated by separate approval. [Render deploys](https://render.com/docs/deploys#manual-deploys) · [Render Free](https://render.com/docs/free) · [Published handoff](../render-staging-handoff.md)
