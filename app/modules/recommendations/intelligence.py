"""Read-only observations from the owned analysis snapshot."""
from collections import defaultdict

from . import rules


def spending_patterns(data, readiness, review):
    if review["data_complete"] and not review["recorded_expense_count"]:
        return {"state": "zero"}
    if readiness["status"] != "SUFFICIENT" or readiness["incomplete_transaction_count"]:
        return {"state": "unknown"}

    groups = defaultdict(lambda: defaultdict(int))
    seen = set()
    for record in data.records:
        if not rules.is_complete_expense_record(record) or record.id in seen:
            continue
        day = record.expense_date
        if not data.month.tracking_start_date <= day <= data.as_of:
            continue
        seen.add(record.id)
        key = (record.category_id, record.category.category_name, day.weekday())
        groups[key][day] += record.amount

    patterns = [
        dict(category=name, weekday=weekday, dates=sorted(d.isoformat() for d in days),
             total=sum(days.values()))
        for (_, name, weekday), days in groups.items() if len(days) >= 3
    ]
    patterns.sort(key=lambda p: (-p["total"], p["category"], p["weekday"]))
    return {"state": "found" if patterns else "none", "patterns": patterns}


def unique_expenses(data):
    return len({r.id for r in data.records if rules.is_complete_expense_record(r)
                and data.month.tracking_start_date <= r.expense_date <= data.as_of}) == len(data.records)


def forecast(data, readiness, review, history, today):
    """Apply the previous daily rate only to remaining days. Round half up once."""
    if not data.month.month_start <= today < data.end or data.as_of != today:
        return {"state": "inactive"}
    checks = readiness["checks"]
    if (not history or data.month.tracking_start_date != data.month.month_start
            or not all(checks[k] for k in ("confirmed_plan", "complete_schedule",
                                           "no_unresolved_tasks", "no_incomplete_transactions"))
            or not unique_expenses(data)
            or not (data.records or readiness["no_expense_task_count"])):
        return {"state": "unknown"}
    remaining = (data.end - today).days
    predicted = (history["total"] * remaining + history["days"] // 2) // history["days"]
    recorded = review["recorded_expense_total"]
    total = recorded + predicted
    basis = {key: history[key] for key in ("month", "total", "days")}
    return dict(state="ready", history=basis, remaining=remaining, recorded=recorded,
                total=total, deviation=total - review["confirmed_allocation_total"])


def adapt_review_schedule(findings, history):
    """Change only follow-up guidance for adjustable categories, never the proposal."""
    rating = history and history["rating"]
    if type(rating) is not int or rating not in (1, 2, 4, 5):
        return
    for finding in findings:
        if finding.get("priority") in {"P1", "P2"} and finding.get("adjustment"):
            finding["follow_up"] = dict(month=history["month"], rating=rating,
                                        days=7 if rating <= 2 else 14)
