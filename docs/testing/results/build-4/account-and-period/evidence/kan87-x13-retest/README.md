# KAN87-X13 native History dialog retest

**PASS** on 5 December 2026 in Chrome 158.0.8127.38 with synthetic data in
disposable SQLite, migrated to `19a01e000004`. The tested commit was
`29a9df589870f47ea9fea404e8e7f47028861ee8` and its tree was
`cb8b5c608eca2a99b14994ee701dcb52a7da206b`.

**Expected result.** The edit dialog opens and exposes controls for the selected transaction.

Chrome clicked the real History row actions for two different transactions.
The selected title and amount appeared in the visible dialog in EN and VI.
Cancel, Escape and Close dismissed it without sending an edit or delete
request. Save sent one request and changed the selected transaction from
50,000 to 75,000 VND. Dismissing the delete confirmation sent no request.
Accepting it removed that transaction, and the comparison row stayed at
35,000 VND.

The test served integrity-checked local copies of Bootstrap 5.3.3 under the
app's existing CSS and JavaScript URLs. Bootstrap transfers focus at the end
of its fade. The first automation attempt sent Escape before that transfer.
The completed retest waited for dialog focus before sending Escape. The app
was unchanged.

- [Browser observations and asset hashes](result.json) and [sanitized HTTP actions](http-actions.log)
- [Open EN dialog](01-history-dialog-en.png) and [open VI dialog](02-history-dialog-vi.png)
- [History after Save](03-history-after-save.png) and [History after Delete](04-history-after-delete.png)
- [Original BLOCKED execution](../browser-retests.json)
