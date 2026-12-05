# KAN-87 defects and retests

## KAN87-D01 · Vietnamese History edit controls use English

| Detail | Value |
| --- | --- |
| Affected verification | KAN87-X11, supporting the existing TC-UC13-UI06 localization design |
| Tested build | Build 4 · `59edced067564e240714701f9c41c5541c697dd8` |
| Observed | 5 December 2026 · Windows · Chrome 158.0.8127.38 · migrated disposable SQLite |
| Severity | Low · mixed UI language |

Open Expense History in Vietnamese with a synthetic transaction. Inspect the
edit form associated with its “Sửa / Xóa” action. The edit heading, title label
and delete action should use Vietnamese. The rendered form displayed “Edit
transaction”, “Transaction title” and “Delete transaction”.

**Retest PASS** on `7443a938546c89f515503d630240df4d224e8e9b`. The shared
edit form now follows the selected locale. Chrome inspected the matching
EN and VI heading, title label and delete action. The rendered edit and
delete forms also passed the spending-total handoff checks. The separate
KAN87-X13 browser retest confirmed native dialog activation with Bootstrap.
[Original failure](evidence/browser-candidate.json) · [Retest](evidence/browser-retests.json)

## KAN87-D02 · Overlapping Actual overwrites a committed No Expense

| Detail | Value |
| --- | --- |
| Affected verification | TC-INT-IT02 · UC16/UC17 concurrent check-in handoff |
| Tested build | Build 4 · `59edced067564e240714701f9c41c5541c697dd8` |
| Observed | 5 December 2026 · Windows · two authenticated Flask clients · migrated disposable SQLite |
| Severity | Medium · concurrent expense state |

Start Actual and No Expense requests for the same pending task. The test
holds both after their first task read and orders their existing month-lock
acquisitions. The approved case expects one success, one conflict, and the
winning committed state. With No Expense first, both returned HTTP 302 and
the task ended RECORDED with one 90,000 VND receipt. With Actual first, Actual
returned HTTP 302 and No Expense returned HTTP 409. Final state was
RECORDED with one 90,000 VND receipt.

The expected outcomes apply to overlapping requests. A fresh Actual check-in
after an already confirmed No Expense remains an approved UC16 path.
**Retest PASS** on `7443a938546c89f515503d630240df4d224e8e9b`. Both lock
orders returned one HTTP 302 and one HTTP 409. When No Expense won, it
retained the confirmed zero with no receipt. When Actual won, its single
90,000 VND receipt remained. A new Actual request after the confirmed zero
was allowed and recorded once.
[Original failure](evidence/browser-candidate.json) · [Retest](evidence/browser-retests.json)

## Existing records

| Reference | Build 4 result | Evidence |
| --- | --- | --- |
| UI01 · TC-UC06-07 | Retest PASS. Both month arrows had English accessibility labels after navigating from the English Dashboard. The submitted workbook retains the earlier FAIL. | [Browser candidate](evidence/browser-candidate.json) |
| B005 · UC13 | Supporting retest PASS. Day, Month and Year navigation opened in EN and VI. The existing KAN-84 closure record stands. | [Browser candidate](evidence/browser-candidate.json) |
| REQ-01 and Dashboard business rules | Requirements acceptance still open. The earlier Dashboard limitation remains applicable. | [Acceptance limitations](acceptance-limitations.md) |
| KAN87-X13 · History modal interaction | Initially BLOCKED when the loopback-only browser could not load Bootstrap. Targeted retest PASS with verified local Bootstrap assets. | [Original BLOCKED result](evidence/browser-retests.json) · [UI retest](evidence/kan87-x13-retest/README.md) |
