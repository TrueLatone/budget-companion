# KAN-92 confirmed decisions

The team confirmed these business rules for Build 4 in the acceptance update supplied on 9 December 2026. [KAN-92 issue](https://clc-team-sv4ti5es.atlassian.net/browse/KAN-92)

| Scope | Confirmed rule |
| --- | --- |
| Reminder clock and window | Use Vietnam local calendar dates (`Asia/Ho_Chi_Minh`). The inclusive range starts today and ends three calendar days later. |
| In-app period | Scope the Dashboard list to the selected owned Budget Period and its boundaries. |
| Eligible bills | Include dated, unpaid recurring and one-off scheduled bills. Exclude paid, overdue and undated tasks. A dated task with a legacy unset payment status remains eligible. |
| Spending comparison | Compare equivalent calendar periods and observe the shorter prior-month boundary. |
| Incomplete check-ins | Show a provisional difference and the applicable warning when missing check-ins leave usable comparison data. |
| Funding | Show positive unallocated funds and show funding shortfalls separately. |
| Notification preferences | Preserve the saved budget-alert and in-app reminder preferences. Email is a separate opt-in. |
| Scheduled email | The team approved email as a Build 4 extension of the existing reminder feature. UCS v1.2 covers UC07 preferences and UC31 in-app reminders. |

The implementation includes upcoming bills from every owned Budget Period
intersecting the email window, including the next month or year. Notification
settings save the current EN/VI locale for future emails, with English as the
fallback. The ledger limits each bill to one accepted delivery per Vietnam date
and holds claims when acceptance is unknown. KAN-94 has a proposed deployment
default of 08:00 `Asia/Ho_Chi_Minh`. See the
[acceptance matrix](acceptance-matrix.md) and [scheduler handoff](kan-94-scheduler.md).
