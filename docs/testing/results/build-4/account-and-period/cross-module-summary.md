# KAN-87 cross-module testing

The existing integration IDs TC-INT-IT01 through TC-INT-IT05 remain supporting
cases. Budget Planning, Expense and workspace checks in this register retain
their existing IDs. The KAN87-X cases record additional supporting tests.

| Workflow | Observed result | Cases |
| --- | --- | --- |
| Account to monthly setup | Browser registration created a normalized account. Sign-in opened Budget Period Management, which created the selected period and opened My Budget. The changed profile email authenticated in a later session. Notification choices persisted through logout and login. | KAN87-X01, TC-UC04-01, TC-UC07-02 |
| Prior setup and savings | All 15 BP-44–BP-58 nodes passed using the existing synthetic fixtures. Copy restrictions and plan inputs were preserved, and target bounds produced the expected proposals or validation. | KAN87-X02 |
| Confirmation and allocation consistency | Confirmation generated 30 Food tasks totaling 3,000,000 VND in the system case. The existing 34-task recovery case retained its schedule. A separate 1,000,000 VND fixture split over 30 days without rounding loss. Original Day, Week and Month views opened. The original 90,000 VND limit and adjusted 100,000 VND limit displayed on their respective pages. | TC-INT-IT01, TC-INT-IT04, BP-28, BP-39 |
| Check-in, duplicate prevention and overlap | Actual and confirmed zero changed only the applicable task states. A retry did not silently duplicate a record. The original overlap failure was retained with its retest. Each lock order yielded one committed action and one conflict on the fix. | TC-INT-IT01, TC-UC16-UI07, TC-INT-IT02 |
| Expense History and Dashboard | Keyword, category, type and reset worked in Chrome. The filtered total was 120,000 VND and reset restored 155,000 VND. With a separate purchase, the Dashboard reflected 100,000, 150,000 and 0 VND after create, edit and delete. The missing-check-in case retained Unknown remaining and tracked the localized completeness warning. | TC-UC19-UI06, TC-INT-IT05, KAN87-X05 |
| Dashboard reminders | Owned default-enabled reminders showed due-today and upcoming bills. Paid and undated items were absent and a payment confirmation removed its row. Month and year boundary, leap-month and Vietnam midnight cases passed. Reads preserved financial data. | TC-UC31-01–05, KAN87-X06–07, KAN87-X09 |
| Recommendations | 10 complete transactions, 3 categories and 30 calendar days met readiness when the completeness gate was satisfied. One below any gate remained insufficient. 80% passed the completeness gate and 75% failed. Readiness, explanation and feedback preserved financial rows. | KAN87-X08–09 |
| Protection | Foreign period, task, and record operations were denied. CSRF checks passed on the tested mutations. An expired logout with a stale form returned to Login and protected URLs stayed private. | BP-34, TC-UC03-04, TC-UC31-05, TC-INT-IT03, KAN87-X10 |
| Localization and responsive layout | EN workspace navigation and month-arrow labels passed. The mobile sidebar preserved context. EN/VI reminder strings and dates passed, with no horizontal overflow at 320 and 390 px. Both Expense navigation locales passed. History form labels passed on retest. | TC-UC06-06–07, KAN87-X07, KAN87-X11–12 |
| Native History modal | The original loopback-only run was blocked without Bootstrap. The targeted Chrome retest used verified local Bootstrap assets and passed selected-record activation, EN/VI content, dismissal, save and delete through the dialog. | KAN87-X13 |

[Case results](test-results.csv) · [Defects and retests](defects.md) · [Acceptance limitations](acceptance-limitations.md)
