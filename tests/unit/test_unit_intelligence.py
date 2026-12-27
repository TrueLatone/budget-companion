from datetime import date
from types import SimpleNamespace as NS

import pytest

from app.modules.dashboard.services import budget_alert
from app.modules.recommendations import intelligence, services


@pytest.mark.parametrize("limit,spent,state", [
    (None, 100, None), (0, 0, None), (0, 1, "exceeded"),
    (101, 80, None), (100, 80, "warning"), (100, 99, "warning"),
    (100, 100, "reached"), (100, 101, "exceeded"),
])
def test_alert(limit, spent, state):
    view = dict(planned=limit, spent=spent)
    assert budget_alert(view, None) == state
    assert budget_alert(view, NS(budget_alerts_enabled=False)) is None
    assert view == dict(planned=limit, spent=spent)


def test_no_selected_month():
    assert budget_alert(None, None) is None


@pytest.mark.parametrize("days,ready,known,state", [
    ([1, 8, 15], True, True, "found"), ([1, 1, 8], True, True, "none"),
    ([1, 8, 15], False, False, "unknown"), ([], False, True, "zero"),
    ([], False, False, "unknown"), ([1, 8, 31], True, False, "none"),
])
def test_weekday_patterns(days, ready, known, state):
    records = [
        NS(id=i+1, category_id=1, category=NS(category_name="Bus"), amount=10,
           record_type="PLANNED" if i else "UNEXPECTED", expense_date=date(2026, 12, day))
        for i, day in enumerate(days)
    ]
    data = NS(month=NS(tracking_start_date=date(2026, 12, 1)), as_of=date(2026, 12, 30),
              records=records + records[:1])
    readiness = dict(status="SUFFICIENT" if ready else "INSUFFICIENT", incomplete_transaction_count=0)
    review = dict(data_complete=known, recorded_expense_count=len(records))
    result = intelligence.spending_patterns(data, readiness, review)
    assert result["state"] == state
    if state == "found":
        assert result["patterns"] == [dict(category="Bus", weekday=1, total=30,
                                            dates=["2026-12-01", "2026-12-08", "2026-12-15"])]
        readiness["incomplete_transaction_count"] = 1
        assert intelligence.spending_patterns(data, readiness, review)["state"] == "unknown"


@pytest.fixture
def projection():
    today = date(2028, 2, 14)
    month = NS(month_start=date(2028, 2, 1), tracking_start_date=date(2028, 2, 1))
    purchase = NS(id=1, category_id=2, record_type="UNEXPECTED", amount=5, expense_date=today)
    data = NS(month=month, end=date(2028, 2, 29), as_of=today, records=[purchase])
    checks = dict(confirmed_plan=True, complete_schedule=True, no_unresolved_tasks=True,
                  no_incomplete_transactions=True)
    return (data, dict(checks=checks, no_expense_task_count=0),
            dict(recorded_expense_total=5, confirmed_allocation_total=100),
            dict(month="2028-01", total=310, days=31), today)


@pytest.mark.parametrize("prior,total", [(310, 155), (0, 5), (1, 5), (2, 6)])
def test_leap_forecast(projection, prior, total):
    projection[3]["total"] = prior
    result = intelligence.forecast(*projection)
    assert result["total"] == total
    assert result["deviation"] == total - 100
    assert result["remaining"] == 15


@pytest.mark.parametrize("invalid", ["duplicate", "missing", "income", "invalid", "unresolved", "later"])
def test_forecast_rejects_bad_history(projection, invalid):
    data, readiness, *_ = projection
    if invalid == "duplicate":
        data.records *= 2
    elif invalid == "missing":
        data.records.clear()
    elif invalid == "income":
        data.records[0].record_type = "INCOME"
    elif invalid == "invalid":
        data.records[0].amount = None
    elif invalid == "later":
        data.records[0].expense_date = data.end
    else:
        readiness["checks"]["no_unresolved_tasks"] = False
    assert intelligence.forecast(*projection)["state"] == "unknown"


@pytest.mark.parametrize("today", [date(2027, 12, 31), date(2028, 2, 29), date(2028, 3, 1)])
def test_forecast_inactive(projection, today):
    assert intelligence.forecast(*projection[:-1], today)["state"] == "inactive"


@pytest.mark.parametrize("rating,days", [(1, 7), (2, 7), (4, 14), (5, 14),
                                         (3, None), (None, None), (True, None), (6, None)])
def test_adapt_schedule_only(rating, days):
    proposal = dict(change_amount=0, constraint_applied="P1_MINIMUM")
    findings = [dict(priority=p, adjustment=proposal.copy()) for p in ("P0", "P1", "P2")]
    intelligence.adapt_review_schedule(findings, dict(month="2026-12", rating=rating, comment="raise spending"))
    assert "follow_up" not in findings[0]
    for finding in findings[1:]:
        assert finding["adjustment"] == proposal
        if days:
            assert finding["follow_up"] == dict(days=days, month="2026-12", rating=rating)
        else:
            assert "follow_up" not in finding


@pytest.mark.parametrize("owner,end", [(2, date(2026, 12, 31)), (1, date(2027, 1, 31)),
                                       (1, date(2026, 11, 30))])
def test_history_must_match_owner_and_calendar(monkeypatch, owner, end):
    def load(user_id, key):
        assert (user_id, key) == (1, "2026-12")
        return NS(month=NS(user_id=owner), end=end)

    monkeypatch.setattr(services, "_load", load)
    assert services._previous_history(NS(month_start=date(2027, 1, 1), user_id=1)) is None
