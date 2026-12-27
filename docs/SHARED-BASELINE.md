# Shared source baseline and integration boundaries

This is a source-only development baseline. See root BASELINE-IDENTITY.json for
the accepted implementation, test execution IDs and public source parents.
The source selection excludes unrelated historical browser helpers, private
runtime configuration, raw reports/environment metadata, Jira/LMS handoffs,
screenshots, database files, dependency caches and submission packages. The
protected integration and sealed submission are retained outside this branch.

Public PR35 contributes the accepted application/deployment source and already
retains original PR36 ancestry. Public PR37 contributes Cypress source; PR38
contributes unit agents/tests. Local accepted changes adapt one unit fixture and
three existing assertion/tool files to the integrated implementation. Their exact
Git blobs match the accepted local baseline. PR39 is evidence-only and is not
replayed: its report/log history remains in its existing public PR and the
protected local integration. No private integration commit is a parent of this
sanitized baseline. Previously public history is not rewritten or erased.

Source hashes describe canonical Git/LF bytes, preserved by `.gitattributes`.
Original accepted Windows execution hashes used CRLF. Equivalence is checked by
Git blob identity and content with CRLF-to-LF normalization, not by replacing raw
execution hashes. New feature/test commits require new output/source identities;
do not relabel old measurements as a run of changed code.

Parallel ownership:

- Financial intelligence: F14 pattern analysis, F15 forecasting, F20 feedback
  adaptation, F32 alerts. Preserve ownership and integer-VND invariants; protect
  existing confirmed budgets/expense history and specify any new side effects.
- System quality: integrity, non-functional/performance testing and release
  management. Keep measured results, environments and baseline assumptions explicit.

Create both workstreams from the same reviewed release commit. Submit separate
reviewed PRs; keep main branch protection intact. If both change the same code,
agree the contract before integration. Synchronize published branches using normal
merges and reviewed conflict resolution; no force push is needed. Integrate the
baseline PR before final feature PR review against main, then rerun regression,
isolated unit and complete instrumented system suites on the combined final SHA.

The existing Render blueprint declares `autoDeployTrigger: off`. That declaration
alone does not verify a live service's selected branch/auto-deploy/preview setting.
Review live provider settings before any publication or merge that could deploy.
No deployment, branch-protection bypass or remote publication is part of local
baseline preparation. An explicit PM publication approval and PR review are
separate steps.
