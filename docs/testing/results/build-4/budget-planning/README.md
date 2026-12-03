# Budget Planning testing

This workspace records the KAN-88 run on the KAN-83 Build 4 package. All 60 Budget Planning cases passed. The focused pytest rerun passed 66 nodes and the full regression passed 657 nodes.

| Item | Contents |
| --- | --- |
| [Test cases](test-cases.csv) | Steps, inputs, and expected results for BP-01 through BP-60 |
| [Test results](test-results.csv) | Actual outcomes, status, and evidence paths for each case |
| [Test execution](test-execution.md) | Source, environment, commands, counts, and limitations |
| [Defects](defects.md) | Retests for the original schedule, confirmation flow, and Vietnamese labels |
| [Evidence](evidence/) | Screenshots of reachable user views and the captured regression summary |
| [Automated](automated/) | Pytest logs and XML, browser checks, HTTP checks, and run metadata |

The old separate schedule action expectation and the original Build 3 outcomes remain in the [Build 3 register](../../build-3/budget-planning/test-results.csv). See the [shared workflow and status definitions](../../../README.md) for the repository's reporting format.
