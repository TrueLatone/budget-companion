# Account coverage for KAN-60 and KAN-67

The 30 case designs cover UC01–UC04, UC07 and UC31, with five designs per
use case. The 15 implemented UC01–UC03 cases passed their supplied expectations
on `440b3f7`. The 15 planned cases remain NOT RUN. TC-UC03-04 passed its
supplied expectation and retains a separate expired-session navigation finding.

UC05 and UC06 use the existing Budget Planning and Workspace case inventory.
`tests/test_budget_periods.py` covers owned-month creation, input validation and
foreign denial. `tests/test_dashboard.py` covers workspace context selection and
navigation. The restricted consolidation maps overlapping sources to one
official count per scenario. [Cases](test-cases.csv) · [Executions](test-results.csv)
