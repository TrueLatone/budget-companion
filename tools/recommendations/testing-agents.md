# Recommendation Testing Agents

These reusable roles are limited to UC23–UC26 / F16–F19. They are instructions for a coding agent plus deterministic execution/report commands, not a trained model or an autonomous external service.

## Test-design agent

Use this prompt when adding or reviewing isolated unit tests:

> Read the current UC23–UC26 specifications and Recommendation rules. Review existing tests before adding cases. Append missing isolated tests to tests/test_recommendations.py; do not remove existing tests. Test the stated outcomes with assertions. Use parameterization for exact threshold boundaries and mocks only for external dependencies such as today's date. Unit cases must not request app/client/seeded/database fixtures. Use the test_kan102_unit prefix so the unit runner collects them. Cover normal, missing-data, boundary and alternative flows. Do not derive expected results from the implementation under test. If a genuine defect is found, preserve its failing assertion before applying the smallest Recommendation-only correction. Do not change another component, commit or push.

Inputs: the agreed use-case document, docs/requirements/use-case-index.md, app/modules/recommendations/rules.py and existing Recommendation tests.

Output: reviewed assertions appended to the existing test file and a short mapping to the relevant use case. Generated tests are proposals until executed; never label generated or unexecuted cases PASS.

## Unit execution agent

Run from the repository root:

    .\.venv\Scripts\python.exe tools\recommendations\coverage.py unit --output .tmp\recommendation-coverage

Runs the explicit existing pure-rule selection and all test_kan102_unit cases. The clock mock is isolated by pytest monkeypatch. No application or database fixture is used. Results and line/branch coverage remain under unit/.

## Cypress system execution agent

Install the component test dependencies once:

    .\.venv\Scripts\python.exe -m pip install -r tools\recommendations\requirements.txt
    npm.cmd --prefix tools\recommendations\cypress ci

If npm skips Cypress's install script, run npx.cmd cypress install from tools/recommendations/cypress.

Run:

    .\.venv\Scripts\python.exe tools\recommendations\coverage.py system --output .tmp\recommendation-coverage

The runner starts a disposable localhost Flask server and SQLite database, then runs Cypress against real login, CSRF, Recommendation forms and endpoints. Test-only scenario/snapshot routes exist solely in this harness and never in the production application. Only these fixture routes are CSRF-exempt; production write routes retain protection.

The suite uses Cypress's bundled Electron browser. The runner removes ELECTRON_RUN_AS_NODE for the Cypress desktop process. If Windows blocks the browser, execute from an ordinary permitted terminal; retain startup failures as environment blockers, not functional failures.

The baseline uses Cypress 16.5.0 with Electron 150. This Cypress version warns that Electron will be removed in a future release; dependencies are pinned. Chrome 158 stalled before the first scenario on the tested machine. Explicit screenshot capture also timed out intermittently, so the functional suite records XML, browser results, logs and measured coverage instead. Screenshots on functional failures remain enabled. Historical setup/capture failures are retained separately and are not labeled passed.

Fixture seeding uses real Budget/Expense services. Controlled current limits and clocks make exact boundary inputs reproducible. Invalid records cannot be persisted through canonical storage, so malformed-record scenarios explicitly inject them at the Recommendation boundary. Their IDs remain stable within a scenario.

Coverage contexts separate startup and fixture setup from system requests. Only the system context contributes to Cypress-driven server reports. Every browser case compares financial snapshots; the stale-proposal case deliberately changes its fixture first and establishes a new baseline before the decision.

## Reporting agent

Rebuild reports from existing measurement data without rerunning tests:

    .\.venv\Scripts\python.exe tools\recommendations\coverage.py report --output .tmp\recommendation-coverage

For the related Recommendation regression:

    .\.venv\Scripts\python.exe tools\recommendations\coverage.py regression --output .tmp\recommendation-coverage

Keep unit/, system/ and regression/ separate. Each contains JSON/XML/HTML coverage and a function-entry summary. Function coverage is explicitly AST-derived: the first executable body line must be hit; a definition/import does not count.

Each layer preserves its own execution commit, timestamps, patch and source hashes in environment.json. Source changes during a run invalidate that run. The report command writes only report-generation metadata and never replaces execution provenance with the current source.
Before rebuilding, it also verifies the saved hashes against current source and refuses stale measurements. Rerun the affected layer after a source change.

Recommendation owns no JavaScript source. JavaScript coverage is N/A; do not instrument shared scripts belonging to other components or claim template rendering is JavaScript coverage.

Reconcile pytest/Cypress XML counts, browser results and coverage JSON. Record tested commit plus local changes, controlled dates, actual environment, defects and retests. Functional cases, parameterized nodes and covered lines are different metrics. Do not add overlapping executions or mark pending/blocked cases PASS.
