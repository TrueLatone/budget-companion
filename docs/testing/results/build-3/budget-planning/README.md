# Budget planning testing

Use this workspace to record Build 3 functional execution and supporting regression tests for budget planning.

Exercise monthly expense setup, plan generation and plan confirmation (UC08–UC10), spending schedule generation and view (UC11–UC12), and manual plan customization (UC27). Check feasibility, protected priorities, available funds and savings. The approved primary workflow is UC10 includes UC11 and automatically creates the schedule in the confirmation transaction. BP-39 retains its historical FAIL against the archived separate-action requirement. Its new acceptance check uses the approved decision. Include UC28 and UC29 in design coverage and record both as NOT RUN on Build 3. See the [requirements and traceability](../../../../requirements/README.md), [PA4 component testing scope](../../../../pa4-test-coverage-matrix.md) and [Build 3 verification](../../../../build3-verification.md).

1. Record the run's commit, tester, environment, case IDs and commands in the [execution report](test-execution.md). Enter each observed outcome and evidence reference in [test results](test-results.csv).
2. Capture inputs, the generated or customized plan, and the confirmation and schedule outcomes relevant to the case. Save reviewed screenshots in [evidence/](evidence/) and approved pytest XML and logs in [automated/](automated/). Use the [shared naming and relative path conventions](../../../README.md#evidence-and-defects).
3. Write reproducible failures in the [defect log](defects.md) and include an approved public issue reference once available. Reference its key in the results row.
4. When requirements change, record the applicable revision, update the case design in the official test case document, and append a result for the retest. Keep prior outcomes and evidence tied to their original revision and commit.
