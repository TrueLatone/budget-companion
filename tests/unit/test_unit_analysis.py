from datetime import date

import pytest

from app.models import Recommendation, MonthlyReview
from app.modules.expenses.presentation import adapt_task, adapt_record
from app.modules.expenses.services import ScheduleState
from app.modules.recommendations import services as rec


@pytest.fixture
def data(month, ledger, allocations, store, stub):
    store.scalar.return_value = None
    stub(rec, "get_budget_month", month)
    stub(rec, "today_vn", date(2026, 5, 1))
    stub(rec.budgets, "get_month", month)
    stub(rec.budgets, "get_confirmed_allocations", allocations)
    stub(rec.budgets, "list_plans", month.plans)
    stub(rec.expenses, "get_schedule_state", ScheduleState("READY", "ready"))
    stub(rec.expenses, "list_tasks", list(map(adapt_task, ledger.tasks)))
    stub(rec.expenses, "list_records", list(map(adapt_record, ledger.records)))
    return ledger


@pytest.mark.parametrize("amount,level", [
    (29999, "PERSONALIZED"), (30000, "PERSONALIZED"), (30001, "NO_ADJUSTMENT"),
    (59999, "NO_ADJUSTMENT"), (60000, "PERSONALIZED"), (60001, "PERSONALIZED"),
])
def test_closed_month_p2_thresholds(data, owner, store, amount, level):
    data.records[-1].amount = amount
    result = rec.analyze_spending(owner.id, "2026-04")
    assert result["recommendation_level"] == level
    assert result["review"]["remaining_vs_plan"] == 50000 - amount
    assert result["completeness"]["coverage_days"] == 30
    assert not result["adjustments_enabled"]
    store.commit.assert_not_called()


@pytest.mark.parametrize("rating,days", [(1, 7), (5, 14), (3, None)])
def test_feedback_changes_follow_up_only(data, owner, allocations, store, stub, rating, days):
    data.records[-1].amount = 60000
    previous = stub(rec, "_previous_history", None)
    baseline = rec.analyze_spending(owner.id, "2026-04")
    previous.return_value = dict(month="2026-03", days=31, total=300000, rating=rating)
    result = rec.generate_recommendations(owner, "2026-04")
    saved = store.add.call_args.args[0].proposed_changes
    assert saved["adjustment"] == baseline["findings"][0]["adjustment"]
    assert saved["changes"] == [] and saved["mode"] == "READ_ONLY"
    assert saved.get("follow_up", {}).get("days") == days
    assert (result["analysis_key"] != baseline["analysis_key"]) == bool(days)
    assert allocations[-1].allocated_amount == 100000


def test_pattern_uses_owned_records_through_cutoff(data, owner):
    rec.analyze_spending(owner.id, "2026-04", "2026-04-15")
    rec.get_budget_month.assert_called_once_with(owner.id, "2026-04")
    rec.expenses.list_records.assert_called_once_with(owner.id, date(2026, 4, 1), date(2026, 4, 15))


def test_previous_period_load_failure_keeps_default_guidance(data, owner, monkeypatch):
    data.records[-1].amount = 60000
    original = rec._load

    def load(user_id, key, cutoff=None):
        if key == "2026-03":
            raise rec.RecommendationServiceError("invalid historical reference", 409)
        return original(user_id, key, cutoff)

    monkeypatch.setattr(rec, "_load", load)
    result = rec.analyze_spending(owner.id, "2026-04")
    assert result["recommendation_level"] == "PERSONALIZED"
    assert "follow_up" not in result["suggestions"][0]


def test_duplicate_generation_is_metadata_only(data, owner, allocations, store):
    data.records[-1].amount = 60000
    result = rec.generate_recommendations(owner, "2026-04")
    assert result["created_count"] == 1
    saved = store.add.call_args.args[0]
    assert isinstance(saved, Recommendation)
    assert saved.reason and saved.expected_impact
    assert saved.proposed_changes["mode"] == "READ_ONLY" and saved.proposed_changes["changes"] == []
    store.scalars.return_value = [saved]
    replay = rec.generate_recommendations(owner, "2026-04")
    assert replay["status"] == "UNCHANGED" and replay["reused_count"] == 1
    store.add.assert_called_once()
    assert allocations[-1].allocated_amount == 100000
    assert allocations[-1].plan.planned_savings == 400000


@pytest.mark.parametrize("state", ["pending", "invalid", "open", "draft", "no_plan"])
def test_incomplete_review_preserves_unknown_balance(data, owner, store, state):
    if state == "pending":
        data.tasks[-1].task_status = "PENDING"
        rec.expenses.list_records.return_value = rec.expenses.list_records.return_value[:-2]
    elif state == "invalid":
        data.records[-1].amount = None
    elif state == "open":
        rec.today_vn.return_value = date(2026, 4, 30)
        data.records[-1].amount = 60000
    else:
        rec.budgets.get_confirmed_allocations.return_value = []
        rec.expenses.list_tasks.return_value = []
        rec.expenses.get_schedule_state.return_value = ScheduleState("UNCONFIRMED", "draft")
        if state == "draft":
            rec.budgets.list_plans.return_value[0].status = "GENERATED"
        else:
            rec.budgets.list_plans.return_value = []
    result = rec.analyze_spending(owner.id, "2026-04")
    assert result["review"]["remaining_vs_plan"] is None
    assert result["review"]["review_status"] == "INCOMPLETE_DATA"
    assert result["suggestions"]
    if state == "invalid":
        assert result["review"]["recorded_expense_total"] == 550000
    if state in ("pending", "draft", "no_plan"):
        assert result["recommendation_level"] == "BASELINE"
    store.add.assert_not_called()


@pytest.mark.parametrize("rating,comment", [(0, ""), (6, ""), (True, ""), (1, "x" * 2001),
                                             (1, "ok"), (5, "x" * 2000)])
def test_feedback_boundaries(data, owner, store, rating, comment):
    if type(rating) is int and 1 <= rating <= 5 and len(comment) <= 2000:
        response = rec.save_monthly_feedback(owner.id, "2026-04", rating, comment)
        assert response["rating"] == rating and response["comment"] == comment
        assert isinstance(store.add.call_args.args[0], MonthlyReview)
    else:
        with pytest.raises(rec.RecommendationServiceError):
            rec.save_monthly_feedback(owner.id, "2026-04", rating, comment)
        store.commit.assert_not_called()


@pytest.mark.parametrize("cutoff", ["2026-05-01", "2026-03-31", "invalid"])
def test_reject_cutoff_outside_selected_month(data, owner, cutoff):
    with pytest.raises(rec.RecommendationServiceError):
        rec.get_monthly_review(owner.id, "2026-04", cutoff)



@pytest.mark.parametrize("action", ["ACCEPT", "REJECT", "stale", "legacy", "invalid", "repeated"])
def test_decision_never_moves_funds(action, owner, month, store, stub, allocations):
    from uuid import uuid4

    proposal = dict(mode="READ_ONLY", changes=[], analysis_key="snapshot")
    if action == "legacy":
        proposal["changes"] = [{"amount": 1}]
    item = Recommendation(id=uuid4(), budget_month_id=month.id, budget_month=month,
                          proposed_changes=proposal, status="ACCEPTED" if action == "repeated" else "PENDING")
    store.scalar.return_value = item
    stub(rec.budgets, "get_month", month)
    stub(rec, "_load", object())
    stub(rec, "_analysis", {"analysis_key": "different" if action == "stale" else "snapshot"})
    detail = rec.get_recommendation(owner.id, item.id)
    assert detail["proposed_changes"]["changes"] == []
    if action in ("ACCEPT", "REJECT"):
        result = rec.decide_recommendation(owner.id, item.id, action, "2026-04-30")
        assert not result["financial_adjustment_applied"]
        assert result["status"] == action + "ED"
        store.commit.assert_called_once()
    else:
        with pytest.raises(rec.RecommendationServiceError) as error:
            rec.decide_recommendation(owner.id, item.id, "?" if action == "invalid" else "ACCEPT")
        assert error.value.status_code == (400 if action == "invalid" else 409)
        store.rollback.assert_called_once()
    store.add.assert_not_called()
    assert [a.allocated_amount for a in allocations] == [100000] * 3 + [200000, 100000]
    assert month.plans[0].planned_savings == 400000
