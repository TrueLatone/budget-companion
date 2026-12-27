from contextlib import nullcontext
from datetime import date
from unittest.mock import Mock

import pytest
from flask import g, session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app import workspace
from app.modules.accounts import auth, routes, services
from app.modules.budget_periods import routes as views, services as periods
from app.modules.budgets.services import BudgetConflict, BudgetNotFound
from app.modules.core import routes as core


def test_register_and_duplicate_rollback(store, monkeypatch):
    monkeypatch.setattr(services, "generate_password_hash", lambda _: "digest")
    user = services.register_user(" A@EXAMPLE.ORG ", "example")
    assert (user.email, user.password_hash) == ("a@example.org", "digest")
    store.add.assert_called_once_with(user)
    store.commit.side_effect = IntegrityError(None, None, Exception())
    with pytest.raises(services.DuplicateEmailError):
        services.register_user(user.email, "example")
    store.rollback.assert_called_once()


@pytest.mark.parametrize("active,valid", [(False, True), (True, False), (True, True)])
def test_authenticate(store, monkeypatch, owner, active, valid):
    owner.is_active = active
    store.scalar.return_value = owner
    check = Mock(return_value=valid)
    monkeypatch.setattr(services, "check_password_hash", check)
    result = services.authenticate_user(owner.email, "secret")
    assert result is (owner if active and valid else None)
    assert check.called == active


def test_change_email(store, owner, monkeypatch):
    monkeypatch.setattr(services, "check_password_hash", lambda _, password: password == "correct")
    with pytest.raises(services.IncorrectCurrentPasswordError):
        services.save_profile(owner, "new@example.org", None, "")
    store.commit.assert_not_called()
    services.save_profile(owner, owner.email, "SAVING", None)
    assert owner.preference.preferred_plan_type == "SAVING"
    store.commit.side_effect = IntegrityError(None, None, Exception())
    store.scalar.return_value = owner.id
    with pytest.raises(services.DuplicateEmailError):
        services.save_profile(owner, "new@example.org", None, "correct")
    store.rollback.assert_called_once()


@pytest.mark.parametrize("fail", [True, False])
def test_opt_in(store, owner, fail):
    if fail:
        store.commit.side_effect = SQLAlchemyError()
    with pytest.raises(SQLAlchemyError) if fail else nullcontext():
        services.save_notification_preferences(owner, budget_alerts_enabled=True,
            payment_reminders_enabled=False, email_reminders_enabled=True, email_reminder_locale="vi")
    assert store.rollback.called == fail
    if not fail:
        assert owner.preference.email_reminders_enabled and not owner.preference.payment_reminders_enabled


@pytest.mark.parametrize("state", ["invalid", "inactive", "valid"])
def test_session_lookup(web, store, owner, state):
    with web.test_request_context():
        session["user_id"] = "bad" if state == "invalid" else str(owner.id)
        owner.is_active = state == "valid"
        store.get.return_value = owner
        auth.load_current_user()
        assert (g.current_user is owner) == owner.is_active
        assert ("user_id" in session) == owner.is_active


@pytest.mark.parametrize("target", ["/dashboard", "//other.example", "https://other.example", ""])
def test_login_redirect_and_logout(web, owner, monkeypatch, target):
    monkeypatch.setattr(routes, "authenticate_user", Mock(return_value=owner))
    with web.test_request_context("/login", query_string={"next": target}, method="POST",
                                  data={"email": owner.email, "password": "example123"}):
        g.current_user = None
        response = routes.login()
        assert response.location == (target if target == "/dashboard" else "/account")
        assert session["user_id"] == str(owner.id)
        g.current_user = owner
        assert routes.logout().location.startswith("/login")
        assert "user_id" not in session


@pytest.mark.parametrize("field,status", [("y", 303), ("yes", 400), ("y", 503)])
def test_preferences_view(web, owner, field, status, monkeypatch):
    save = Mock(side_effect=SQLAlchemyError() if status == 503 else None)
    monkeypatch.setattr(routes, "save_notification_preferences", save)
    monkeypatch.setattr(routes, "render_template", Mock(return_value="form"))
    with web.test_request_context(method="POST", data={"notification_settings": "1",
                                                      "email_reminders_enabled": field}):
        g.current_user = owner
        result = routes.notification_preferences()
        assert (result[1] if isinstance(result, tuple) else result.status_code) == status
        assert save.called == (status != 400)


@pytest.mark.parametrize("amount", [True, -1, 2**63, 0, 1000, 2**63 - 1])
def test_create_period_limits(store, owner, amount):
    if type(amount) is not int or not 0 <= amount < 2**63:
        with pytest.raises(ValueError):
            periods.create_budget_month(owner.id, "2024-02", amount)
        store.add.assert_not_called()
    else:
        result = periods.create_budget_month(owner.id, "2024-02", amount, planning_unit=1)
        assert result.tracking_start_date == date(2024, 2, 1)
        assert result.available_vnd == amount
        store.commit.assert_called_once()


def test_period_duplicate_and_invalid_start(store, owner, month):
    with pytest.raises(ValueError, match="Tracking"):
        periods.create_budget_month(owner.id, "2024-02", 0, date(2024, 3, 1))
    store.commit.side_effect = IntegrityError(None, None, Exception())
    store.scalar.return_value = month
    with pytest.raises(periods.DuplicateBudgetMonthError):
        periods.create_budget_month(owner.id, "2026-04", 0)
    store.rollback.assert_called_once()


def test_period_writes(store, month, monkeypatch):
    monkeypatch.setattr(periods, "_write_month", lambda *_: nullcontext(month))
    periods.update_available_vnd(month, 0)
    assert month.available_vnd == 0
    periods.delete_month(month.user_id, month.id)
    assert store.execute.call_count == 9
    store.delete.assert_called_once_with(month)
    locked = Mock(plans=[1])
    monkeypatch.setattr(periods, "_write_month", lambda *_: nullcontext(locked))
    with pytest.raises(BudgetConflict):
        periods.update_available_vnd(month, 1000)


@pytest.mark.parametrize("day", ["28", "29", "", "0"])
def test_create_form(web, owner, month, monkeypatch, day):
    create = Mock(return_value=month)
    monkeypatch.setattr(views, "create_budget_month", create)
    monkeypatch.setattr(views, "render_template", lambda *a, **kw: kw["form"])
    with web.test_request_context(method="POST", data=dict(month="2099-02", available_vnd="1000",
                                                          tracking_start_day=day)):
        g.current_user = owner
        result = views.create()
        if day == "28":
            assert session["active_budget_month_id"] == str(month.id)
            assert create.call_args.kwargs["tracking_start_date"] == date(2099, 2, 28)
        else:
            assert result.errors
            create.assert_not_called()


def test_select_and_remove(web, owner, month, monkeypatch):
    monkeypatch.setattr(views, "get_budget_month", Mock(return_value=month))
    remove = Mock()
    monkeypatch.setattr(views, "delete_month", remove)
    with web.test_request_context(method="POST", data=dict(confirm_month=str(month.id))):
        g.current_user = owner
        assert views.select(month.id).status_code == 302
        assert session["active_budget_month_id"] == str(month.id)
        assert views.remove(month.id).status_code == 302
        remove.assert_called_once_with(owner.id, month.id)
        assert "active_budget_month_id" not in session


def test_workspace_and_language(web, store, month, owner):
    with web.test_request_context("/?month=2026-04&lang=vi"):
        store.scalar.return_value = month
        web.before_request_funcs[None][0]()
        g.current_user = owner
        assert workspace.select_month(owner.id) is month
        ctx = {}
        web.update_template_context(ctx)
        assert ctx["workspace_money"](1234) == "1.234 ₫"
        assert "month=2026-04" in ctx["language_url"]("en")
        assert str(month.id) in ctx["workspace_links"](month)["expenses"]
        assert "bc_language=vi" in web.process_response(web.response_class("ok")).headers["Set-Cookie"]
    with web.test_request_context("/?month=2026-13"), pytest.raises(BudgetNotFound):
        workspace.select_month(owner.id)


def test_database_health_redacts_errors(web, store):
    with web.app_context():
        assert core.health().json["status"] == "ok"
        assert core.database_health().json["database"] == "connected"
        store.execute.side_effect = SQLAlchemyError("private")
        response, code = core.database_health()
        assert code == 503 and b"private" not in response.data
