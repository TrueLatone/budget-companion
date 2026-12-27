"""KAN-25 read-only Dashboard projections over verified canonical services."""

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta

from app.modules.budget_periods.services import list_budget_months
from app.modules.budgets import services as budgets
from app.modules.dashboard.breakdown import build_breakdown
from app.modules.expenses import services as expenses
from app.modules.recommendations import services as recommendations

BALANCE_MONTHS = 6
TREND_MONTHS = 3


def list_payment_reminders(user_id, month, today):
    """Read scheduled, unpaid bills for the selected month and Vietnam date."""
    month_start = month.month_start
    month_end = month_start.replace(day=monthrange(month_start.year, month_start.month)[1])
    return expenses.list_upcoming_unpaid_bills(
        user_id, today, month_id=month.id, start=month_start, end=month_end,
    )


def _month_number(value):
    return (value.year - 1) * 12 + value.month - 1


def _month_start(number):
    year, month = divmod(number, 12)
    return date(year + 1, month + 1, 1)


def _chart(points, series):
    maximum = max((point[key] or 0 for point in points for key in series), default=0)
    quarter = max(1, (maximum + 3) // 4)
    unit = 10 ** (len(str(quarter)) - 1)
    step = next(unit * factor for factor in (1, 2, 5, 10) if unit * factor >= quarter)
    ceiling = step * 4
    return {
        "ticks": [step * interval for interval in range(4, -1, -1)],
        "points": [
            point | {"heights": {
                key: (point[key] or 0) * 100_000 // ceiling / 1000 for key in series
            }}
            for point in points
        ],
    }


def _comparison_day(month_start, cutoff):
    if cutoff < month_start:
        return None
    if month_start == date.min:
        return cutoff.day
    previous_end = month_start - timedelta(days=1)
    return min(cutoff.day, previous_end.day)


def _spending_point(user_id, start, month, today, comparison_day, selected_data=None):
    point = dict(start=start, observed=None, total=None, same=None, missing_checkins=False, tracking_gap=False,
                 status="incomplete", total_status="unavailable", comparison_status="incomplete")
    if month is None or start > today:
        return point

    end = start.replace(day=monthrange(start.year, start.month)[1])
    recorded_until = min(end, today)
    short_month = comparison_day is not None and comparison_day > end.day
    matching_day = (
        start.replace(day=comparison_day)
        if comparison_day is not None and comparison_day <= recorded_until.day else None
    )
    if selected_data is None:
        tasks = expenses.list_tasks(user_id, start, end)
        records = expenses.list_records(user_id, start, recorded_until)
        state = expenses.get_schedule_state(user_id, month.id)
    else:
        tasks, records, state = selected_data

    # A future assignment does not make spending through an earlier date unknown.
    # Monthly bills with a due date are checked against that date, not their window end.
    unconfirmed_due = [
        task.payment_due_date or task.period_end for task in tasks
        if task.display_status not in expenses.CONFIRMED_STATUSES
    ]
    ready = state.code == "READY"
    full_coverage = month.tracking_start_date == start
    tracked = month.tracking_start_date <= recorded_until
    known_to_date = ready and tracked and all(due > recorded_until for due in unconfirmed_due)
    missing_checkins = matching_day is not None and any(due <= matching_day for due in unconfirmed_due)
    tracking_gap = matching_day is not None and not (ready and full_coverage)
    known_same = matching_day is not None and not tracking_gap and not missing_checkins

    observed = sum(record.amount for record in records if record.expense_date <= recorded_until)
    same_records = [record for record in records if record.expense_date <= matching_day] if matching_day else []
    same = sum(record.amount for record in same_records) if same_records or known_same else None
    full_known = full_coverage and known_to_date and end < today
    current = start == today.replace(day=1)
    known_so_far = current and known_to_date and full_coverage
    comparison_status = "complete" if known_same else "partial" if same is not None else "incomplete"
    if short_month:
        comparison_status = "short_month"
    return point | dict(
        observed=observed if observed or (known_to_date and full_coverage) else None,
        total=observed if full_known else None,
        same=same,
        missing_checkins=missing_checkins,
        tracking_gap=tracking_gap,
        status="complete" if full_known or known_so_far else "incomplete",
        total_status="complete" if full_known else "open" if known_so_far else "incomplete",
        comparison_status=comparison_status,
    )


def _spending_change(selected, prior):
    if prior is None or selected["same"] is None or prior["same"] is None:
        return None, None, None
    # A tracking gap makes the amounts incomparable even if individual check-ins are also missing.
    if selected["tracking_gap"] or prior["tracking_gap"]:
        return None, None, None

    amount = selected["same"] - prior["same"]
    if not (selected["missing_checkins"] or prior["missing_checkins"]):
        return amount, None, None

    if selected["missing_checkins"] and prior["missing_checkins"]:
        return None, amount, "both"
    return None, amount, "selected" if selected["missing_checkins"] else "previous"


def _window_months(end, size):
    return range(max(0, end - size + 1), end + 1)


def _max_window_offset(anchor, oldest, size):
    return max(0, anchor - oldest - size + 1)


def _spending_window(user_id, month, offset, size, *, compare=False):
    owned = {_month_number(item.month_start): item for item in list_budget_months(user_id)}
    anchor = _month_number(month.month_start)
    oldest = min(owned, default=anchor)
    offset = min(max(0, offset), _max_window_offset(anchor, oldest, size))
    today = expenses.today_vn()
    comparison_day = None
    if compare:
        period = expenses.resolve_period("month", month.month_start.isoformat())
        comparison_day = _comparison_day(month.month_start, min(today, period.end))
    return [
        _spending_point(user_id, _month_start(number), owned.get(number), today, comparison_day)
        for number in _window_months(anchor - offset, size)
    ]


def build_trend_window(user_id, month, offset):
    return _chart(_spending_window(user_id, month, offset, TREND_MONTHS), ("observed",))


def build_balance_window(user_id, month, offset):
    points = _spending_window(user_id, month, offset, BALANCE_MONTHS, compare=True)
    return _chart(points, ("total", "same"))


def _spending_history(user_id, month, months, today, cutoff, summary, state, history_offset, trend_offset):
    anchor = _month_number(month.month_start)
    owned = {_month_number(item.month_start): item for item in months}
    oldest = min(anchor, min(owned, default=anchor))
    history_max = _max_window_offset(anchor, oldest, BALANCE_MONTHS)
    offset = min(max(0, history_offset), history_max)
    trend_max = _max_window_offset(anchor, oldest, TREND_MONTHS)
    trend_offset = min(max(0, trend_offset), trend_max)
    trend_numbers = _window_months(anchor - trend_offset, TREND_MONTHS)
    history_numbers = _window_months(anchor - offset, BALANCE_MONTHS)
    numbers = {anchor, *trend_numbers, *history_numbers}
    previous = anchor - 1
    if previous >= 0:
        numbers.add(previous)
    comparison_day = _comparison_day(month.month_start, cutoff)
    points = {
        number: _spending_point(
            user_id, _month_start(number), owned.get(number), today, comparison_day,
            (summary["tasks"], summary["records"], state) if number == anchor else None,
        )
        for number in sorted(numbers)
    }
    selected, prior = points[anchor], points.get(previous)
    delta, provisional_delta, missing = _spending_change(selected, prior)
    history = [points[number] for number in history_numbers]
    return dict(
        trend=_chart([points[number] for number in trend_numbers], ("observed",)),
        trend_offset=trend_offset, trend_max_offset=trend_max,
        same_period=_chart(history, ("total", "same")),
        comparison_day=comparison_day,
        delta=delta,
        provisional_delta=provisional_delta,
        missing_checkins=missing,
        tracking_gap=selected["tracking_gap"] or bool(prior and prior["tracking_gap"]),
        history_offset=offset, history_max_offset=history_max,
        older_offset=min(offset + BALANCE_MONTHS, history_max) if offset < history_max else None,
        newer_offset=max(0, offset - BALANCE_MONTHS) if offset > 0 else None,
        first_month=history[0]["start"], last_month=history[-1]["start"],
    )


def _progress_rows(allocations, summary):
    spent_by_allocation = defaultdict(int)
    unexpected = 0
    for record in summary["records"]:
        task = record.task
        if task:
            spent_by_allocation[task.raw_task.allocation_id] += record.amount
        elif record.record_type == expenses.RECORD_UNEXPECTED:
            unexpected += record.amount

    rows = []
    for allocation in allocations:
        spent = spent_by_allocation[allocation.id]
        planned = allocation.allocated_amount
        rows.append(dict(
            title=allocation.budget_expense.expense_name,
            priority=allocation.budget_expense.priority.lower(),
            spent=spent, planned=planned,
            bar_percent=min(100, spent * 100 // planned) if planned else 0,
        ))
    return rows, unexpected


def _daily_progress(summary, day):
    days_remaining = (summary["period"].end - day).days + 1
    spent_before_day = defaultdict(int)
    for record in summary["records"]:
        if record.expense_date < day and record.task_id:
            spent_before_day[record.task.raw_task.allocation_id] += record.amount

    entries = expenses.build_day_items({
        "tasks": [task for task in summary["tasks"] if task.assigned_date == day],
        "due_tasks": [task for task in summary["due_tasks"] if task.payment_due_date == day],
    }, day, covering_tasks=summary["tasks"])
    rows = []
    for entry in entries:
        task = entry.task
        status = task.display_status
        spending = summary["planned_by_task"].get(task.task_id)
        spent = spending.amount if spending else 0
        planned = task.current_limit
        allocation = task.raw_task.allocation
        remaining = max(0, allocation.allocated_amount - spent_before_day[allocation.id])
        rows.append(dict(
            id=task.id, title=task.title, priority=task.priority.lower(),
            pending=status not in expenses.CONFIRMED_STATUSES,
            no_expense=status == expenses.STATUS_NO_EXPENSE, frequency=task.schedule_tag,
            spent=spent, planned=planned, daily_goal=remaining // days_remaining,
            bar_percent=min(100, spent * 100 // planned) if planned else 0,
        ))
    return sorted(rows, key=lambda row: not row["pending"])


def budget_alert(view, preference):
    """Compare recorded purchases with confirmed spending limits, excluding savings."""
    if not view or (preference is not None and not preference.budget_alerts_enabled):
        return None
    limit, spent = view["planned"], view["spent"]
    if limit is None or not spent:
        return None
    if spent > limit:
        return "exceeded"
    if spent == limit:
        return "reached"
    if spent * 5 >= limit * 4:
        return "warning"
    return None


def build_dashboard(user_id, month_id, *, months=None, history_offset=0, trend_offset=0, progress_day=None):
    month = budgets.get_month(user_id, month_id)
    if months is None:
        months = list_budget_months(user_id)
    allocations = budgets.get_confirmed_allocations(user_id, month.id)
    plans = budgets.list_plans(user_id, month.id)
    plan = next((budgets.get_plan(user_id, month.id, item.id) for item in plans if item.status == "CONFIRMED"), None)
    period = expenses.resolve_period("month", month.month_start.isoformat())
    summary = expenses.build_summary(user_id, period)
    state = expenses.get_schedule_state(user_id, month.id)
    completeness = recommendations.get_completeness(user_id, month.month_start.strftime("%Y-%m"))
    today = expenses.today_vn()
    cutoff = min(today, period.end)

    tracking_start = month.tracking_start_date
    has_progress_day = tracking_start <= cutoff
    day = (progress_day if progress_day and tracking_start <= progress_day <= cutoff else cutoff)
    daily_progress = _daily_progress(summary, day) if has_progress_day else []
    monthly_progress, unexpected = _progress_rows(allocations, summary)

    # Confirmed allocations are monthly totals. Never add them to the scheduled
    # limits: those tasks are a distribution of the very same money.
    planned = sum(a.allocated_amount for a in allocations) if allocations else None
    savings = plan.planned_savings if plan else None
    saved_total = planned + savings if planned is not None else None
    actual = summary["actual_total"]  # Observed PLANNED/UNEXPECTED purchases only.
    known = bool(summary["data_complete"] and state.code == "READY")
    funding_difference = month.available_vnd - saved_total if saved_total is not None else None

    groups = {priority: dict(id=priority.lower(), priority=priority,
                            planned=0 if allocations else None, spent=0, records=0)
              for priority in ("P0", "P1", "P2")}
    for allocation in allocations:
        groups[allocation.budget_expense.priority]["planned"] += allocation.allocated_amount
    categories = {}
    records = []
    for record in summary["records"]:
        priority = record.priority  # Adapter resolves nullable PLANNED priority from its canonical task.
        if priority not in groups:
            raise expenses.ValidationError("A spending record has no valid priority.")
        groups[priority]["spent"] += record.amount
        groups[priority]["records"] += 1
        category_id = str(record.category_id)
        if category_id not in categories:
            categories[category_id] = dict(id=category_id, name=record.category_name, amount=0, records=[])
        categories[category_id]["amount"] += record.amount
        records.append(dict(id=str(record.id), title=record.title or record.category_name,
                            category_id=category_id, category_name=record.category_name, priority=priority, amount=record.amount,
                            date=record.expense_date, record_type=record.record_type))

    for row in groups.values():
        row["bar_percent"] = min(100, row["spent"] * 100 // row["planned"]) if row["planned"] else 0
        row["remaining"] = row["planned"] - row["spent"] if known else None

    records.sort(key=lambda row: (row["date"], row["id"]), reverse=True)
    for record in records:
        categories[record["category_id"]]["records"].append(record)
    breakdown, category_details = build_breakdown(categories.values())
    counts = summary["counts"]
    return dict(
        month=month, plan=plan, schedule_state=state, completeness=completeness,
        planned=planned, savings=savings, saved_total=saved_total, spent=actual,
        spending=_spending_history(user_id, month, months, today, cutoff, summary, state, history_offset, trend_offset),
        monthly_progress=monthly_progress, daily_progress=daily_progress, unexpected=unexpected,
        progress_day=day if has_progress_day else None,
        remaining=planned - actual if known else None, data_complete=known,
        available=month.available_vnd, funding_difference=funding_difference,
        unallocated=max(0, funding_difference) if funding_difference is not None else month.available_vnd if plan is None else None,
        funding_shortfall=max(0, -funding_difference) if funding_difference is not None else None,
        groups=list(groups.values()), breakdown=breakdown, category_details=category_details,
        recent=records[:5], records=records,
        counts=counts, task_count=len(summary["tasks"]), missing=counts["pending"] + counts["unrecorded"],
        period=period, cutoff=cutoff, today=today,
    )
