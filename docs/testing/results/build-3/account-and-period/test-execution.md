# Account and Budget Period execution

Build 3 `440b3f75a9e233b08bed74e6053e36ce089df307` was tested on 28 November
2026 in Asia/Ho_Chi_Minh using Linux, Python 3.14.6, SQLite 3.53.2 and Chrome
for Testing 158. UC01–UC03 had 15 PASS as designed. UC04, UC07 and UC31 had
15 NOT RUN. The existing Account and Budget Period selection passed 28 nodes,
the local supplementary suite passed 23, and the full baseline passed 622.

### Verification and evidence

The restricted evidence includes logs, JUnit, browser results and three
screenshots with synthetic data. Chrome verified registration, login, both
remember-me options across a clean restart, logout and protected navigation.
UC05 and UC06 reuse existing design inventories.

[Case designs](test-cases.csv) · [Result rows](test-results.csv) · [Defect note](defects.md)
