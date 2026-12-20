"""Call one view at a time with a request context and mocked service boundaries."""
from datetime import datetime
from uuid import uuid4

import pytest
from flask import g

from app.modules.budgets import routes as budget
from app.modules.expenses import routes as expense
from app.modules.recommendations import routes as rec


@pytest.fixture
def render(stub):
    for module in (budget, expense, rec):
        stub(module, "render_template", None).side_effect = lambda template, **context: context


@pytest.mark.parametrize("view", ["year", "month"])
def test_budget_summary(web, owner, month, allocations, stub, render, view):
    stub(budget, "list_budget_months", [month])
    stub(budget, "select_month", month)
    stub(budget.services, "list_categories", [])
    stub(budget.services, "list_expenses", [a.budget_expense for a in allocations])
    stub(budget.services, "list_plans", month.plans)
    stub(budget.services, "plan_breakdown", {})
    with web.test_request_context("/budget?view=" + view):
        g.current_user = owner
        page = budget.index()
        if view == "year":
            assert page["summaries"] == [(month, month.plans[0], 600000)]
        else:
            assert page["locked"] and page["summary_plan"] == month.plans[0]
            assert "rent" in page["existing_names"]


@pytest.mark.parametrize("locked", [False, True])
def test_generate_view(web, owner, month, allocations, stub, locked):
    stub(budget.services, "get_month", month)
    stub(budget.services, "list_categories", [])
    stub(budget.services, "list_plans", month.plans if locked else [])
    generate = stub(budget.services, "generate_budget_plans", [])
    with web.test_request_context(method="POST", data={"savings_target": "1000"}):
        g.current_user = owner
        if locked:
            with pytest.raises(budget.services.BudgetConflict):
                budget.generate(month.id)
            generate.assert_not_called()
        else:
            assert budget.generate(month.id).location.endswith("#compare")
            assert generate.call_args.kwargs["savings_target"] == "1000"


@pytest.mark.parametrize("snapshot", ["", "current"])
def test_manual_confirmation_requires_snapshot(web, owner, month, allocations, stub, snapshot):
    plan = month.plans[0]
    plan.status, plan.plan_type = "GENERATED", "MANUAL"
    stub(budget.services, "get_plan", plan)
    confirm = stub(budget.services, "confirm_and_schedule", plan)
    with web.test_request_context(method="POST", data=dict(confirm_snapshot=snapshot)):
        g.current_user = owner
        if snapshot:
            assert "view=month" in budget.confirm(month.id, plan.id).location
            confirm.assert_called_once_with(owner.id, month.id, plan.id, expected_fingerprint=snapshot)
        else:
            with pytest.raises(budget.services.BudgetConflict):
                budget.confirm(month.id, plan.id)
            confirm.assert_not_called()


def test_labels_and_missing_amounts(web, ledger):
    with web.test_request_context():
        g.ui_locale = "en"
        task = ledger.tasks[0]
        assert budget.budget_task_label(task) == "Rent"
        assert budget.budget_category_label(task.allocation.budget_expense.category) == "Rent"
        assert expense.format_vnd(1000) == "1.000 ₫" and expense.format_vnd(None) == "—"
        assert expense.format_date(task.assigned_date) == "01/04/2026"
        assert expense.format_datetime(datetime(2026, 4, 30, 17)) == "01/05/2026 00:00"
        assert expense.difference(None, 1) is None and expense.difference(1, 2) == -1
        assert expense.status_label(task) == expense.STATUS_LABELS_EN["WITHIN_BUDGET"]
        assert expense.status_class(task) == expense.STATUS_CLASSES["WITHIN_BUDGET"]
        assert expense.priority_label("unknown") == expense.schedule_label("unknown") == "unknown"


@pytest.mark.parametrize("action", ["actual", "no_expense", "invalid"])
def test_checkin_view(web, owner, stub, action):
    checkin = stub(expense.services, "checkin_task", None)
    stub(expense, "_prompt_duplicate", None)
    stub(expense, "_user_id", owner.id)
    with web.test_request_context(method="POST", data=dict(action=action, tag="DAILY", date="2026-04-01",
                                                          submission_token="retry")):
        g.current_user = owner
        if action == "invalid":
            with pytest.raises(expense.ValidationError):
                expense.checkin(uuid4())
            checkin.assert_not_called()
        else:
            location = expense.checkin(uuid4()).location
            assert "tag=DAILY" in location and "date=2026-04-01" in location
            assert checkin.call_args.kwargs["idempotency_key"] == "retry"


@pytest.mark.parametrize("view,service", [
    ("edit_record", "update_record"), ("delete_record", "delete_record"),
    ("set_payment_status", "set_payment_status"),
])
def test_return_to_history(web, owner, stub, view, service):
    action = stub(expense.services, service, None)
    stub(expense, "_user_id", owner.id)
    with web.test_request_context(method="POST", data=dict(page="history", start="2026-04-01")):
        g.current_user = owner
        target = uuid4()
        assert "history?start=2026-04-01" in getattr(expense, view)(target).location
        assert action.call_args.args[:2] == (owner.id, target)


@pytest.mark.parametrize("view,service", [("analysis", "analyze_spending"), ("completeness", "get_completeness"),
                                          ("monthly_review", "get_monthly_review")])
def test_analysis_query_requires_user(web, owner, stub, view, service):
    read = stub(rec.services, service, {"status": "ok"})
    with web.test_request_context("/?month=2026-04&as_of=2026-04-30"):
        g.current_user = None
        assert getattr(rec, view)()[1] == 401
        read.assert_not_called()
        g.current_user = owner
        assert getattr(rec, view)().json == {"status": "ok"}
        read.assert_called_once_with(owner.id, "2026-04", "2026-04-30")


@pytest.mark.parametrize("status,code", [("GENERATED", 201), ("UNCHANGED", 200),
                                        ("SKIPPED_INSUFFICIENT_DATA", 200)])
def test_generate_response(web, owner, stub, status, code):
    stub(rec.services, "generate_recommendations", dict(status=status, as_of="2026-04-30", month="2026-04"))
    with web.test_request_context(method="POST", json=dict(month="2026-04")):
        g.current_user = owner
        assert rec.generate()[1] == code
    with web.test_request_context(method="POST", data=dict(month="2026-04")):
        g.current_user = owner
        assert "as_of=2026-04-30" in rec.analyze().location


@pytest.mark.parametrize("rating", ["5", "bad", "9" * 5000, ""])
def test_form_feedback(web, owner, stub, rating):
    save = stub(rec.services, "save_monthly_feedback", dict(rating=5 if rating else None, comment="ok"))
    with web.test_request_context(method="POST", data=dict(month="2026-04", rating=rating, comment="ok")):
        g.current_user = owner
        if rating in ("", "5"):
            assert "month=2026-04" in rec.monthly_feedback().location
            save.assert_called_once_with(owner.id, "2026-04", 5 if rating else None, "ok")
        else:
            with pytest.raises(rec.services.RecommendationServiceError):
                rec.monthly_feedback()
            save.assert_not_called()


def test_reject_and_explain(web, owner, month, stub):
    key = uuid4()
    stub(rec.services, "get_recommendation", dict(budget_month_id=str(month.id)))
    decide = stub(rec.services, "decide_recommendation", dict(status="REJECTED"))
    with web.test_request_context(method="POST", json=dict(decision="REJECT")):
        g.current_user = owner
        assert rec.explain(key).json["budget_month_id"] == str(month.id)
        assert rec.decide(key).json["status"] == "REJECTED"
        assert str(month.id) in rec.dismiss(key).location
        decide.assert_called_with(owner.id, key, "REJECT")



@pytest.mark.parametrize("view,anchor,expected", [("month", "2026-04-30", 600000),
                                                 ("week", "2026-04-02", 600000),
                                                 ("day", "2026-04-30", 0)])
def test_initial_schedule_excludes_updated_limits(web, owner, month, ledger, stub, render,
                                                   view, anchor, expected):
    from app.modules.expenses.presentation import adapt_task
    from app.modules.expenses.services import ScheduleState

    stub(budget.services, "get_month", month)
    stub(budget.services, "list_plans", month.plans)
    stub(expense.services, "get_schedule_state", ScheduleState("READY", "ok"))
    ledger.tasks[0].current_limit += 10000
    stub(expense.services, "list_tasks", list(map(adapt_task, ledger.tasks)))
    with web.test_request_context(query_string=dict(view=view, date=anchor)):
        g.current_user = owner
        page = budget.schedule(month.id)
        assert page["total"] == expected and page["month_total"] == 600000
        assert len(page["continuing"]) == (5 if view == "day" else 0)


@pytest.mark.parametrize("mode", ["missing", "tampered", "stale", "valid"])
def test_customize_excludes_fixed_allocations(web, owner, month, allocations, stub, render, mode):
    plan = month.plans[0]
    plan.status = "GENERATED"
    stub(budget.services, "get_month", month)
    stub(budget.services, "get_plan", plan)
    stub(budget.services, "list_plans", [plan])
    stub(budget.services, "customization_fingerprint", "latest")
    save = stub(budget.services, "save_manual_plan", plan)
    fields = {"allocation_" + str(a.budget_expense_id): "100000" for a in allocations[3:]}
    if mode == "missing":
        fields.clear()
    if mode == "tampered":
        fields["allocation_" + str(allocations[0].budget_expense_id)] = "1"
    if mode == "stale":
        save.side_effect = budget.services.BudgetConflict("stale")
    with web.test_request_context(method="POST", data=fields | {"plan_snapshot": "old"}):
        g.current_user = owner
        result = budget.customize(month.id, plan.id)
        if mode == "valid":
            assert result.status_code == 302
            assert save.call_args.kwargs["expected_fingerprint"] == "old"
        else:
            assert result[1] == (409 if mode == "stale" else 400)
            assert save.called == (mode == "stale")


def test_history_filters_do_not_change_summary(web, owner, month, ledger, stub, render):
    from app.modules.expenses.presentation import adapt_record

    stub(expense, "_user_id", owner.id)
    stub(expense.services, "today_vn", month.month_start)
    stub(expense.services, "find_month", month)
    stub(expense.services, "refresh_unrecorded", 0)
    stub(expense.services, "list_categories", [])
    stub(expense.services, "build_summary", {"records": list(map(adapt_record, ledger.records))})
    query = dict(start="2026-04-30", end="2026-04-01", q="rent", record_type="planned",
                 category_id=str(ledger.records[0].category_id))
    with web.test_request_context(query_string=query):
        g.current_user = owner
        result = expense.history()
        assert result["start"] == month.month_start and result["end"].day == 30
        assert len(result["records"]) == 2 and result["total"] == 100000
        assert len(result["summary"]["records"]) == 10
