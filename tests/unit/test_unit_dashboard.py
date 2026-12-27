from datetime import date

import pytest
from flask import g

from app.modules.dashboard import routes, services as dash
from app.modules.dashboard.breakdown import build_breakdown
from app.modules.expenses.presentation import adapt_record, adapt_task
from app.modules.expenses.services import ScheduleState, TaskSpending


@pytest.fixture
def dashboard(month, allocations, stub, ledger):
    stub(dash.budgets, "get_month", month)
    stub(dash, "list_budget_months", [month])
    stub(dash.budgets, "get_confirmed_allocations", allocations)
    stub(dash.budgets, "list_plans", month.plans)
    stub(dash.budgets, "get_plan", month.plans[0])
    stub(dash.recommendations, "get_completeness", {"status": "SUFFICIENT"})
    stub(dash.expenses, "today_vn", date(2026, 5, 1))
    stub(dash.expenses, "get_schedule_state", ScheduleState("READY", "ok"))
    tasks = list(map(adapt_task, ledger.tasks))
    records = list(map(adapt_record, ledger.records))
    stub(dash.expenses, "list_tasks", tasks)
    stub(dash.expenses, "list_records", records)
    period = dash.expenses.resolve_period("month", "2026-04-01")
    summary = dict(tasks=tasks, records=records, due_tasks=[], period=period,
                   actual_total=600000, data_complete=True, counts=dict(pending=0, unrecorded=0),
                   planned_by_task={t.task_id: TaskSpending(t.records) for t in tasks})
    stub(dash.expenses, "build_summary", summary)
    return summary


@pytest.mark.parametrize("complete", [True, False])
def test_dashboard_preserves_observed_spending(dashboard, complete, month):
    dashboard["data_complete"] = complete
    view = dash.build_dashboard(month.user_id, month.id)
    assert view["spent"] == 600000 and view["savings"] == 400000
    assert view["remaining"] == (0 if complete else None)
    assert len(view["daily_progress"]) == len(view["monthly_progress"]) == 5
    assert len(view["recent"]) == 5 and len(view["records"]) == 10
    assert view["spending"]["delta"] is None
    assert [row["spent"] for row in view["groups"]] == [300000, 200000, 100000]


@pytest.mark.parametrize("offset", [-1, 0, 999])
def test_chart_windows_clamp_and_keep_gaps(dashboard, month, offset):
    trend = dash.build_trend_window(month.user_id, month, offset)
    balance = dash.build_balance_window(month.user_id, month, offset)
    assert len(trend["points"]) == 3 and len(balance["points"]) == 6
    assert trend["points"][0]["observed"] is None
    assert balance["points"][-1]["total"] == 600000
    assert max(trend["ticks"]) >= 600000


@pytest.mark.parametrize("selected,prior,reason", [(True, True, "both"), (False, True, "previous"),
                                                    (True, False, "selected"), (False, False, None)])
def test_provisional_delta(selected, prior, reason):
    current = dict(same=90, tracking_gap=False, missing_checkins=selected)
    previous = dict(same=100, tracking_gap=False, missing_checkins=prior)
    expected = (None, -10, reason) if reason else (-10, None, None)
    assert dash._spending_change(current, previous) == expected
    current["tracking_gap"] = True
    assert dash._spending_change(current, previous) == (None, None, None)


@pytest.mark.parametrize("count", [0, 1, 4, 5, 10])
def test_donut_preserves_shares(count):
    rows, raw = build_breakdown([dict(id=i, amount=i+1) for i in range(count)])
    assert len(rows) == min(count, 4)
    assert sum(r["amount"] for r in rows) == sum(r["amount"] for r in raw)
    assert sum(r["share"] for r in rows) == (1000 if count else 0)
    assert all(0 < r["label"]["y"] < 100 for r in rows)


def test_dashboard_view_navigation(web, month, owner, stub):
    stub(routes, "select_month", month)
    stub(routes, "list_budget_months", [month])
    stub(dash, "build_dashboard", dict(today=month.month_start, progress_day=month.month_start,
                                      planned=100000, spent=80000,
                                      spending=dict(history_offset=0, trend_offset=0)))
    bills = stub(dash.expenses, "list_upcoming_unpaid_bills", [])
    stub(dash, "build_trend_window", {})
    stub(dash, "build_balance_window", {})
    stub(routes, "render_template", None).side_effect = lambda *a, **kw: kw
    with web.test_request_context("/dashboard?progress=day&chart=breakdown"):
        g.current_user = owner
        page = routes.index()
        assert page["budget_alert"] == "warning"
        assert bills.call_args.kwargs["end"] == date(2026, 4, 30)
        assert "progress=day" in page["dashboard_url"]("top")
        assert page["compact_money"](999) == "999" and page["compact_money"](1500).startswith("1.5")
        assert routes.trend()["kind"] == "trend"
        assert routes.balance_window()["kind"] == "same"
