# KAN-87 browser evidence

The [candidate log](browser-candidate.json) records functional Chrome checks
on `59edced`. The [retest log](browser-retests.json) records the affected
workflows on `7443a93` and the History modal environment blocker. The result
CSV links to the relevant screenshot where one was captured. PNG exports were
reviewed and retained without optional image metadata. The accounts, amounts,
IDs and record titles in them are synthetic.

| Evidence | Observation |
| --- | --- |
| [Expired logout](59edced-TC-UC03-04.png) | The stale form returned to Login. |
| [Profile update](59edced-TC-UC04-01.png) | A fresh sign-in opened the updated profile. |
| [Reminder panel](59edced-TC-UC31-01.png) | Eligible due dates, unpaid status and planned amount. |
| [Vietnamese reminder panel](59edced-KAN87-X07.png) | Localized reminder list at a mobile viewport. |
| [History filter](59edced-TC-UC19-UI06.png) | Reset restored both synthetic purchases. |
| [Original History form](59edced-KAN87-X11-fail.png) | English form labels under VI. |
| [History form localization retest](7443a93-KAN87-X11.png) | The rendered edit form follows the locale. |
| [Native History dialog retest](kan87-x13-retest/README.md) | Selected record, native EN and VI dialogs, and actual edit and delete submissions. |

## Procedure corrections

- The first profile-validation script reloaded a rejected POST. The audited
  TC-UC04-03 run reopened Account with a fresh GET and verified saved state.
- The intermediate budget-period script matched wording that was more
  specific than the approved BP-02 expected result. The audited browser
  run observed the actual duplicate alert, Open month action and unchanged
  database rows.
- The first concurrency harness reused a purchase key between two
  independent tasks. The audited TC-INT-IT02 run used distinct keys,
  preserved the candidate failure and retested both lock orders on the fix.
