from contextlib import nullcontext
from datetime import date, timedelta

import pytest

from app.modules.expenses import duplicates, presentation as ui, services as svc, validators
from app.modules.expenses.scheduling import build_task_schedule


@pytest.mark.parametrize("raw", ["", 0, -1, True, "1.1", 2**63, "1" * 20])
def test_invalid_amount(raw):
    with pytest.raises(validators.ValidationError):
        validators.parse_amount(raw)


@pytest.mark.parametrize("raw", ["", "1/2/2026", "2026-02-29"])
def test_invalid_date(raw):
    with pytest.raises(validators.ValidationError):
        validators.parse_date(raw)


@pytest.mark.parametrize("field,value", [("title", ""), ("title", "a"*121),
                                         ("category", "x"*101), ("note", "x"*2001)])
def test_unexpected_form_limits(field, value):
    form = dict(title="snack", amount=1, expense_date="2026-04-30")
    with pytest.raises(validators.ValidationError):
        validators.validate_record_form(form | {field: value}, require_title=True)


@pytest.mark.parametrize("frequency,count", [("DAILY", 30), ("WEEKLY", 5), ("MONTHLY", 1)])
def test_schedule_conserves_funds(allocations, month, frequency, count):
    row = allocations[0]
    row.budget_expense.allocation_frequency = frequency
    row.budget_expense.due_day = 31
    periods = build_task_schedule(row, month.month_start)
    assert len(periods) == count and sum(p.original_limit for p in periods) == 100000
    assert periods[-1].period_end.day == 30
    if count == 1:
        assert periods[0].payment_due_date == date(2026, 4, 30)
    with pytest.raises(svc.ValidationError):
        build_task_schedule(row, date(2026, 5, 1))
    row.plan.status = "GENERATED"
    with pytest.raises(svc.ValidationError):
        build_task_schedule(row, month.month_start)


@pytest.mark.parametrize("code", ["NO_EXPENSES", "NO_PLAN", "UNCONFIRMED", "NO_ALLOCATIONS",
                                  "NOT_SCHEDULED", "INCOMPLETE", "CONFLICT", "READY"])
def test_schedule_diagnostics(stub, store, month, allocations, ledger, code):
    stub(svc, "get_month", month)
    stub(svc.budgets, "list_expenses", [] if code == "NO_EXPENSES" else [allocations[0].budget_expense])
    if code == "UNCONFIRMED":
        month.plans[0].status = "GENERATED"
    stub(svc.budgets, "list_plans", [] if code in ("NO_PLAN", "NO_EXPENSES") else month.plans)
    stub(svc.budgets, "get_confirmed_allocations", [] if code == "NO_ALLOCATIONS" else allocations)
    if code == "CONFLICT":
        ledger.tasks[0].original_limit += 1
    store.scalars.return_value = {"NOT_SCHEDULED": [], "INCOMPLETE": ledger.tasks[:-1]}.get(code, ledger.tasks)
    assert svc.get_schedule_state(month.user_id, month.id).code == code
    store.add.assert_not_called()


def test_schedule_replay_and_conflict(stub, store, month, allocations, ledger):
    stub(svc.budgets, "get_confirmed_allocations", allocations[:1])
    created = svc.schedule_locked_month(month)
    assert created[0].current_limit == 100000 and created[0].task_status == "PENDING"
    store.scalars.return_value = ledger.tasks[:1]
    assert svc.schedule_locked_month(month) == ledger.tasks[:1]
    store.add.assert_called_once()
    ledger.tasks[0].original_limit += 1
    with pytest.raises(svc.ExpenseConflict):
        svc.schedule_locked_month(month)


def test_display_deadline_and_record_source(ledger, owner, month):
    task = ui.adapt_task(ledger.tasks[0])
    assert task.user_id == str(owner.id) and task.task_status == "RECORDED"
    assert task.display_status == "WITHIN_BUDGET"
    assert task.plan_item.is_active and task.plan_item.priority == task.priority
    assert task.plan_item.title == task.title and task.plan_item.schedule_tag == "MONTHLY"
    assert task.meal_guidance is None and task.planned_amount == task.original_limit
    record = task.records[0]
    record.raw_record.budget_month = month
    assert record.record_id == str(record.id) and record.user_id == str(owner.id)
    assert record.budget_month_id == month.id and record.category.id == record.category_id
    assert record.category and str(record.category) == task.title
    assert record.actual_amount_source == "USER_ENTERED"
    record.raw_record.amount = task.current_limit
    assert record.actual_amount_source == "PLANNED" and task.display_status == "OVER_BUDGET"
    task.raw_task.records.clear()
    task.raw_task.task_status = "PENDING"
    deadline = task.checkin_deadline_at
    assert ui.get_task_status(task, deadline) == "PENDING"
    assert ui.get_task_status(task, deadline + timedelta(seconds=1)) == "UNRECORDED"
    task.raw_task.task_status = "NO_EXPENSE"
    assert ui.get_task_status(task) == "NO_EXPENSE"


@pytest.mark.parametrize("view,day", [("day", 1), ("week", 7), ("month", 29), ("year", 365)])
def test_leap_navigation(view, day):
    anchor = "2024-02-29" if view != "month" else "2024-01-31"
    period = ui.resolve_period(view, anchor)
    assert (ui.build_navigation(period)["next"] - period.anchor).days == day


def test_calendar_counts_once(ledger):
    tasks = list(map(ui.adapt_task, ledger.tasks))
    records = list(map(ui.adapt_record, ledger.records))
    tasks[0].raw_task.payment_due_date = date(2026, 4, 2)
    days = [d for week in ui.build_month_calendar(tasks, records, 2026, 4) for d in week if d]
    assert len(days) == 30 and sum(d.plan_total for d in days) == 600000
    assert sum(d.actual_total for d in days) == 600000
    summary = dict(tasks=tasks, records=records, due_tasks=tasks[:1], month_complete={4: True})
    assert len(ui.build_month_items(summary)) == 5
    cards = ui.build_year_months(summary, 2026)
    assert len(cards) == 12 and cards[3].actual_total == 600000
    items = ui.build_day_items(dict(tasks=[], due_tasks=tasks[:1]), days[1].day, covering_tasks=tasks)
    totals = ui.summarize_day_items(items)
    assert totals.due_only_count == 1 and totals.continuing_count == 4
    assert totals.assigned_plan_total == 0


def test_summary_incomplete_schedule_hides_balance(ledger, allocations, month, stub, store):
    for key, value in dict(list_tasks=list(map(ui.adapt_task, ledger.tasks)), list_due_tasks=[],
                           list_records=list(map(ui.adapt_record, ledger.records)), planned_records_for_tasks={}).items():
        stub(svc, key, value)
    stub(svc.budgets, "get_confirmed_allocations", allocations)
    store.scalars.return_value = [month]
    period = ui.resolve_period("month", "2026-04-01")
    summary = svc.build_summary(month.user_id, period)
    assert summary["difference"] == 0 and summary["confirmed"] == 5
    store.scalars.return_value = []
    assert svc.build_summary(month.user_id, period)["difference"] is None


@pytest.fixture
def writes(month, ledger, stub, store):
    stub(svc.budgets, "_write_month", nullcontext(month))
    stub(svc, "today_vn", date(2026, 4, 30))
    task = ledger.tasks[0]
    stub(svc, "_get_task", task)
    store.get.return_value = task.allocation.budget_expense.category
    store.scalar.return_value = None
    return task


@pytest.mark.parametrize("action", ["planned", "actual", "no_expense"])
def test_checkin(writes, month, store, action):
    writes.records.clear()
    result = svc.checkin_task(month.user_id, writes.id, action=action, amount_raw="999", idempotency_key="once")
    if action == "no_expense":
        assert result.task_status == "NO_EXPENSE"
        store.add.assert_not_called()
    else:
        assert result.task_status == "RECORDED"
        assert store.add.call_args.args[0].amount == (999 if action == "actual" else 100000)


def test_bill_and_conflicting_checkin(writes, month):
    with pytest.raises(svc.ExpenseConflict):
        svc.checkin_task(month.user_id, writes.id, action="no_expense")
    with pytest.raises(svc.ValidationError):
        svc.set_payment_status(month.user_id, writes.id, "paid")
    writes.payment_due_date = month.month_start
    assert svc.set_payment_status(month.user_id, writes.id, "paid").payment_status == "PAID"


def test_unexpected_replay_edit_and_delete(writes, month, store, stub):
    form = dict(budget_month_id=month.id, expense_date="2026-04-30", title="Lost key",
                category=str(store.get.return_value.id), priority="P2", amount=20000,
                idempotency_key="once", budget_impact_scope="monthly")
    first = svc.create_unexpected_record(month.user_id, form)
    assert first.amount == 20000 and first.budget_impact_scope == "MONTHLY"
    store.scalar.return_value = first.raw_record
    assert svc.create_unexpected_record(month.user_id, form).raw_record is first.raw_record
    store.add.assert_called_once()
    with pytest.raises(svc.ExpenseConflict):
        svc.create_unexpected_record(month.user_id, form | {"amount": 20001})
    stub(svc, "_get_record", first.raw_record)
    updated = svc.update_record(month.user_id, first.id, form | {"amount": 1})
    assert updated.amount == 1
    svc.delete_record(month.user_id, first.id)
    store.delete.assert_called_once_with(first.raw_record)


def test_duplicate_confirmation_bound_to_owner(web, owner):
    with web.test_request_context():
        keys = [duplicates.add_pending(flow="record", target="task", action="actual", back={},
                                       record_id=i, user_id=owner.id) for i in range(3)]
        assert duplicates.peek_pending(keys[0]) is None
        assert duplicates.take_pending(keys[1])["record_id"] == "1"
        assert duplicates.take_pending(keys[1]) is None
        assert duplicates.confirmation_token(keys[2], owner.id) != duplicates.confirmation_token(keys[2], "other")



@pytest.mark.parametrize("tag", ["MONTHLY", "DAY_OF_MONTH", "WEEKLY"])
def test_task_queries_scope_to_month_and_user(store, ledger, month, tag):
    store.scalars.return_value = ledger.tasks[:1]
    dates = (month.user_id, month.month_start, date(2026, 4, 30))
    tasks = svc.list_tasks(*dates, schedule_tag=tag)
    bills = svc.list_due_tasks(*dates, schedule_tag=tag, month_id=month.id)
    assert bills[0].id == tasks[0].id == ledger.tasks[0].id
    query = store.scalars.call_args.args[0].compile()
    assert month.id in query.params.values() and month.user_id in query.params.values()
    assert ("MONTHLY" if tag == "DAY_OF_MONTH" else tag) in query.params.values()


def test_bill_window_clips_at_month_end(stub, ledger, month):
    ledger.tasks[0].payment_status = "PAID"
    ledger.tasks[1].payment_status = "UNPAID"
    due = stub(svc, "list_due_tasks", list(map(ui.adapt_task, ledger.tasks[:2])))
    today, end = date(2026, 4, 29), date(2026, 4, 30)
    result = svc.list_upcoming_unpaid_bills(month.user_id, today, end=end)
    assert [bill.id for bill in result] == [ledger.tasks[1].id]
    due.assert_called_once_with(month.user_id, today, end, month_id=None)
    assert svc.list_upcoming_unpaid_bills(month.user_id, today, start=date(2026, 5, 3)) == []


def test_record_lookup_checks_ownership_and_linked_task(store, ledger, month, stub):
    from uuid import uuid4

    record = ledger.records[0]
    record.budget_month = month
    stub(svc, "today_vn", date(2026, 4, 30))
    stub(svc.budgets, "get_month", month)
    store.scalar.side_effect = [record.id, record, record.task]
    found = svc.get_submission(month.user_id, month.id, "key")
    assert found.id == record.id and found.task.id == record.task_id
    store.scalar.side_effect = [record]
    record.category.user_id = uuid4()
    with pytest.raises(svc.NotFoundError, match="category"):
        svc.get_record(month.user_id, record.id)
    store.scalar.side_effect = [None]
    with pytest.raises(svc.NotFoundError, match="Task"):
        svc.get_task(month.user_id, record.task_id)


def test_grouped_spending_uses_latest_metadata(stub, ledger, month, store):
    task = ledger.tasks[0]
    stub(svc, "_get_task", task)
    stub(svc, "today_vn", date(2026, 4, 30))
    lookup = stub(svc, "_get_record", None)
    # The integrated service loads owned tasks with their records in one query.
    # Supply that repository boundary, including ownership/date relationships.
    for record in task.records:
        record.budget_month = month
    task.records[:] = list(reversed(task.records))
    store.scalars.return_value = [task]
    grouped = svc.planned_records_for_tasks(month.user_id, [task.id])
    assert grouped[str(task.id)].amount == 100000
    assert grouped[str(task.id)].expense_date.day == 30
    assert [record.expense_date.day for record in grouped[str(task.id)].records] == [1, 30]
    lookup.assert_not_called()
    store.scalars.return_value = ledger.records[:2]
    lookup.side_effect = ledger.records[:2]
    assert svc.list_records(month.user_id, month.month_start, task.period_end, schedule_tag="DAILY") == []
