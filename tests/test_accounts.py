from datetime import timedelta
import re
from urllib.parse import urlsplit

import pytest
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.datastructures import MultiDict
from werkzeug.security import check_password_hash

from app.extensions import db
from app.models import BudgetMonth, User, UserPreference
from app.modules.budget_periods.services import create_budget_month


def register(client, email="student@example.com", password="correct-horse"):
    return client.post(
        "/register",
        data={
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )


def login(client, email="student@example.com", password="correct-horse", **query):
    return client.post("/login", query_string=query, data={"email": email, "password": password})


def test_registration_normalizes_email_and_hashes_password(client, app):
    response = register(client, email="  Student@Example.COM ")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    with app.app_context():
        user = db.session.scalar(db.select(User))
        assert user.email == "student@example.com"
        assert user.password_hash != "correct-horse"
        assert check_password_hash(user.password_hash, "correct-horse")


def test_duplicate_email_is_rejected_case_insensitively(client):
    assert register(client).status_code == 302
    response = register(client, email="STUDENT@example.com")

    assert response.status_code == 200
    assert b"already exists" in response.data


def test_login_and_logout(client):
    register(client)

    response = login(client)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/account")
    assert client.get("/account").status_code == 200

    response = client.post("/logout")
    assert response.status_code == 302
    assert client.get("/account").status_code == 302


def test_login_rejects_wrong_password(client):
    register(client)
    response = login(client, password="not-the-password")

    assert response.status_code == 200
    assert b"Invalid email or password" in response.data


def test_login_does_not_redirect_to_external_next_url(client):
    register(client)
    response = login(client, next="https://example.net/phishing")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/account")


def test_login_rejects_ambiguous_scheme_relative_next_url(client):
    register(client)
    response = login(client, next="///example.net/phishing")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/account")


def test_invalid_session_user_is_cleared(client):
    with client.session_transaction() as session:
        session["user_id"] = "not-a-uuid"

    assert client.get("/account").status_code == 302
    with client.session_transaction() as session:
        assert "user_id" not in session


def test_csrf_rejects_unprotected_registration(app):
    app.config["WTF_CSRF_ENABLED"] = True
    csrf_client = app.test_client()

    response = csrf_client.post(
        "/register",
        data={
            "email": "student@example.com",
            "password": "correct-horse",
            "confirm_password": "correct-horse",
        },
    )

    assert response.status_code == 400


@pytest.fixture
def account_settings(client, app):
    assert register(client).status_code == 302
    assert register(client, email="other@example.com").status_code == 302
    assert login(client).status_code == 302
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.email == "student@example.com"))
        other = db.session.scalar(db.select(User).where(User.email == "other@example.com"))
        other.preference = UserPreference(preferred_plan_type="LIFESTYLE")
        create_budget_month(other.id, "2026-12", 98_765_000)
        month = create_budget_month(user.id, "2026-11", 4_321_000)
        ids = (user.id, other.id, month.id)
    with client.session_transaction() as session:
        session["active_budget_month_id"] = str(ids[2])
    return ids


def test_profile_saves_normalized_email_with_current_password(client, app, account_settings):
    user_id, other_id, month_id = account_settings
    with app.app_context():
        original_hash = db.session.get(User, user_id).password_hash
    response = client.post("/account?lang=en", data={
        "email": "  New.Student@Example.COM ", "current_password": "correct-horse",
        "preferred_plan_type": "NONE", "user_id": str(other_id), "password_hash": "forged",
        "is_active": "false",
    }, follow_redirects=True)

    assert [r.status_code for r in response.history] == [303]
    assert b"Your profile settings were saved." in response.data
    assert b'value="new.student@example.com"' in client.get("/account").data
    with app.app_context():
        user, other = db.session.get(User, user_id), db.session.get(User, other_id)
        assert user.email == "new.student@example.com" and user.is_active
        assert user.password_hash == original_hash and user.preference is None
        assert other.email == "other@example.com" and other.preference.preferred_plan_type == "LIFESTYLE"
    with client.session_transaction() as session:
        assert session["user_id"] == str(user_id)
        assert session["active_budget_month_id"] == str(month_id)
    assert client.get(f"/dashboard?budget_month_id={month_id}").status_code == 200
    client.post("/logout")
    assert login(client).status_code == 200
    assert login(client, email="new.student@example.com").status_code == 302


def test_budget_preference_saves_and_clears_without_changing_funds_or_notifications(client, app, account_settings):
    user_id, other_id, month_id = account_settings
    response = client.post("/account?lang=vi", data={
        "email": "student@example.com", "preferred_plan_type": "BALANCED",
        "available_vnd": "1", "budget_alerts_enabled": "false", "payment_reminders_enabled": "false",
    }, follow_redirects=True)
    html = response.get_data(as_text=True)
    assert "Đã lưu cài đặt hồ sơ của bạn." in html
    assert "4.321.000 ₫" in html and "98.765.000 ₫" not in html
    assert '<option selected value="BALANCED">Cân bằng</option>' in html
    with app.app_context():
        preference = db.session.get(User, user_id).preference
        assert preference.preferred_plan_type == "BALANCED"
        assert preference.budget_alerts_enabled and preference.payment_reminders_enabled
        preference.payment_reminders_enabled = False
        db.session.commit()
    assert client.post("/account", data={"email": "student@example.com", "preferred_plan_type": "NONE"}).status_code == 303
    with app.app_context():
        preference = db.session.get(User, user_id).preference
        assert preference.preferred_plan_type is None and not preference.payment_reminders_enabled
        assert db.session.get(User, other_id).preference.preferred_plan_type == "LIFESTYLE"
        assert db.session.get(BudgetMonth, month_id).available_vnd == 4_321_000


@pytest.mark.parametrize(("data", "lang", "message"), [
    ({"email": "wrong-email"}, "en", "Invalid email address."),
    ({"preferred_plan_type": "INVALID"}, "vi", "Vui lòng chọn một giá trị trong danh sách."),
    ({"preferred_plan_type": ""}, "en", "This field is required."),
    ({"email": "new@example.com", "current_password": ""}, "en", "Enter your correct current password"),
    ({"email": "new@example.com", "current_password": "private-wrong-password"}, "vi", "Nhập đúng mật khẩu hiện tại"),
    ({"email": "OTHER@example.com", "current_password": "correct-horse"}, "en", "already exists"),
])
def test_profile_validation_leaves_saved_settings_unchanged(client, app, account_settings, data, lang, message):
    user_id, _, _ = account_settings
    assert client.post("/account", data={"email": "student@example.com", "preferred_plan_type": "BALANCED"}).status_code == 303
    response = client.post(f"/account?lang={lang}", data={
        "email": "student@example.com", "preferred_plan_type": "MANUAL", **data,
    })
    assert response.status_code == 200
    assert message in response.get_data(as_text=True)
    assert b"private-wrong-password" not in response.data
    with app.app_context():
        user = db.session.get(User, user_id)
        assert user.email == "student@example.com" and user.preference.preferred_plan_type == "BALANCED"


def test_cancel_profile_changes_renders_saved_settings_without_a_write(client, account_settings):
    assert client.post("/account", data={"email": "student@example.com", "preferred_plan_type": "SAVING"}).status_code == 303
    invalid = client.post("/account", data={"email": "draft@example.com", "preferred_plan_type": "MANUAL"})
    assert b'value="draft@example.com"' in invalid.data
    assert b'href="/account?lang=en">Cancel<' in invalid.data
    reopened = client.get("/account?lang=en")
    assert b'value="student@example.com"' in reopened.data
    assert b'<option selected value="SAVING">Saving</option>' in reopened.data


def test_profile_save_failure_rolls_back_both_changes_and_can_retry(client, app, account_settings, monkeypatch):
    user_id, _, _ = account_settings
    assert client.post("/account", data={"email": "student@example.com", "preferred_plan_type": "BALANCED"}).status_code == 303
    new_settings = {"email": "new@example.com", "preferred_plan_type": "MANUAL", "current_password": "correct-horse"}

    def failed_commit():
        db.session.flush()
        raise SQLAlchemyError("Simulated failure after both writes were flushed")

    with monkeypatch.context() as patch:
        patch.setattr(db.session, "commit", failed_commit)
        response = client.post("/account?lang=vi", data=new_settings)
    assert response.status_code == 503
    assert "Không thể lưu cài đặt hồ sơ." in response.get_data(as_text=True)
    assert b"correct-horse" not in response.data
    with app.app_context():
        saved = db.session.get(User, user_id)
        assert saved.email == "student@example.com" and saved.preference.preferred_plan_type == "BALANCED"
    assert client.post("/account", data=new_settings).status_code == 303
    with app.app_context():
        saved = db.session.get(User, user_id)
        assert saved.email == "new@example.com" and saved.preference.preferred_plan_type == "MANUAL"


def test_profile_posts_require_login_and_valid_csrf(client, app, account_settings):
    user_id, _, _ = account_settings
    data = {"email": "student@example.com", "preferred_plan_type": "MANUAL"}
    assert urlsplit(app.test_client().post("/account", data=data).location).path == "/login"
    app.config["WTF_CSRF_ENABLED"] = True
    other_token = account_csrf_token(app.test_client().get("/login"))
    token = account_csrf_token(client.get("/account"))
    assert client.post("/account", data=data).status_code == 400
    assert client.post("/account", data={**data, "csrf_token": other_token}).status_code == 400
    with app.app_context():
        assert db.session.get(User, user_id).preference is None
    assert client.post("/account", data={**data, "csrf_token": token}).status_code == 303


def account_csrf_token(response):
    return re.search(rb'name="csrf_token"[^>]* value="([^"]+)"', response.data).group(1).decode()


def test_logout_with_expired_session_and_stale_token_redirects_to_local_login(client, app, account_settings):
    app.config["WTF_CSRF_ENABLED"] = True
    token = account_csrf_token(client.get("/account"))
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(seconds=-1)

    response = client.post("/logout?lang=vi&next=https://example.net", data={"csrf_token": token})

    assert response.status_code == 302
    assert response.location == "/login?lang=vi"
    assert "Set-Cookie" not in response.headers
    assert urlsplit(client.get("/dashboard").location).path == "/login"


def test_active_logout_still_requires_valid_csrf(client, app, account_settings):
    app.config["WTF_CSRF_ENABLED"] = True
    assert client.get("/logout").status_code == 405
    assert client.post("/logout").status_code == 400
    assert client.post("/logout", data={"csrf_token": "invalid"}).status_code == 400
    account = client.get("/account")
    assert account.status_code == 200
    response = client.post("/logout?next=//example.net", data={"csrf_token": account_csrf_token(account)})
    assert response.location == "/login?lang=en"
    assert urlsplit(client.get("/account").location).path == "/login"


NOTIFICATION_URL = "/account/notification-preferences"
NOTIFICATION_FIELDS = ("budget_alerts_enabled", "payment_reminders_enabled")


def notification_selections(response):
    html = response.get_data(as_text=True)
    inputs = [re.search(rf'<input\b[^>]*\bid="{name}"[^>]*>', html).group() for name in NOTIFICATION_FIELDS]
    return tuple(bool(re.search(r"\schecked(?:[=>\s])", field)) for field in inputs)


@pytest.mark.parametrize(("lang", "labels"), [
    ("en", ("Notification preferences", "Budget alerts", "Recurring expense reminders", "Save preferences")),
    ("vi", ("Tùy chọn thông báo", "Cảnh báo ngân sách", "Nhắc thanh toán khoản chi định kỳ", "Lưu tùy chọn")),
])
def test_notification_defaults_are_enabled_and_opening_settings_does_not_create_a_row(
    client, app, account_settings, lang, labels,
):
    user_id, _, _ = account_settings
    response = client.get(f"/account?lang={lang}")
    assert response.status_code == 200
    assert all(label in response.get_data(as_text=True) for label in labels)
    assert notification_selections(response) == (True, True)
    assert notification_selections(client.get("/account")) == (True, True)
    with app.app_context():
        assert db.session.get(User, user_id).preference is None


def test_unchecked_notification_defaults_can_both_be_disabled_and_persist_after_login(client, app, account_settings):
    user_id, _, _ = account_settings
    response = client.post(f"{NOTIFICATION_URL}?lang=vi", data={"notification_settings": "1"}, follow_redirects=True)
    assert [step.status_code for step in response.history] == [303]
    assert response.history[0].location == "/account?lang=vi#account-notification-preferences"
    assert "Đã lưu tùy chọn thông báo của bạn." in response.get_data(as_text=True)
    assert notification_selections(response) == (False, False)
    with app.app_context():
        preference = db.session.get(User, user_id).preference
        assert preference.preferred_plan_type is None
        assert preference.budget_alerts_enabled is False and preference.payment_reminders_enabled is False
    assert client.post("/logout").status_code == 302
    assert login(client).status_code == 302
    assert notification_selections(client.get("/account")) == (False, False)


@pytest.mark.parametrize(("budget_alerts", "payment_reminders"), [(True, False), (False, True), (True, True)])
def test_notification_choices_save_independently_and_preserve_profile_and_month(
    client, app, account_settings, budget_alerts, payment_reminders,
):
    user_id, other_id, month_id = account_settings
    with app.app_context():
        user = db.session.get(User, user_id)
        user.preference = UserPreference(
            preferred_plan_type="BALANCED", budget_alerts_enabled=not budget_alerts,
            payment_reminders_enabled=not payment_reminders,
        )
        original_hash = user.password_hash
        db.session.commit()
    data = {"notification_settings": "1"}
    data.update({name: "y" for name, enabled in zip(NOTIFICATION_FIELDS, (budget_alerts, payment_reminders)) if enabled})
    response = client.post(f"{NOTIFICATION_URL}?lang=en", data=data, follow_redirects=True)

    assert b"Your notification preferences were saved." in response.data
    assert notification_selections(response) == (budget_alerts, payment_reminders)
    assert b'<option selected value="BALANCED">Balanced</option>' in response.data
    with app.app_context():
        user, other = db.session.get(User, user_id), db.session.get(User, other_id)
        assert user.email == "student@example.com" and user.password_hash == original_hash
        assert user.preference.preferred_plan_type == "BALANCED"
        assert user.preference.budget_alerts_enabled is budget_alerts
        assert user.preference.payment_reminders_enabled is payment_reminders
        assert other.preference.preferred_plan_type == "LIFESTYLE"
        assert other.preference.budget_alerts_enabled and other.preference.payment_reminders_enabled
        assert db.session.get(BudgetMonth, month_id).available_vnd == 4_321_000


@pytest.mark.parametrize(("values", "lang", "error"), [
    ([('budget_alerts_enabled', 'false')], "en", "Submit this preference using its checkbox."),
    ([('payment_reminders_enabled', 'y'), ('payment_reminders_enabled', 'y')], "vi", "Hãy dùng ô chọn"),
    ([('unsupported_category', 'y')], "en", "Invalid notification preferences."),
    ([('preferred_plan_type', 'MANUAL'), ('email', 'forged@example.com')], "en", "Invalid notification preferences."),
    ([('user_id', 'foreign')], "vi", "Tùy chọn thông báo không hợp lệ."),
    ([('notification_settings', '2')], "en", "Invalid notification preferences."),
], ids=["invalid-value", "duplicate-value", "unknown-category", "profile-fields", "foreign-owner", "duplicate-marker"])
def test_invalid_notification_submission_preserves_saved_settings(client, app, account_settings, values, lang, error):
    user_id, other_id, _ = account_settings
    with app.app_context():
        db.session.get(User, user_id).preference = UserPreference(
            preferred_plan_type="SAVING", budget_alerts_enabled=False, payment_reminders_enabled=True,
        )
        db.session.commit()
    data = MultiDict([("notification_settings", "1"), *values])
    if data.get("user_id"):
        data["user_id"] = str(other_id)
    response = client.post(f"{NOTIFICATION_URL}?lang={lang}", data=data)

    assert response.status_code == 400
    assert error in response.get_data(as_text=True)
    assert notification_selections(client.get("/account")) == (False, True)
    with app.app_context():
        user, other = db.session.get(User, user_id), db.session.get(User, other_id)
        assert user.email == "student@example.com" and user.preference.preferred_plan_type == "SAVING"
        assert other.email == "other@example.com" and other.preference.preferred_plan_type == "LIFESTYLE"
        assert other.preference.budget_alerts_enabled and other.preference.payment_reminders_enabled


def test_empty_notification_post_does_not_disable_preferences(client, account_settings):
    assert client.post(NOTIFICATION_URL).status_code == 400
    assert notification_selections(client.get("/account")) == (True, True)


def test_existing_notification_selections_are_preserved_when_leaving_without_saving(client, app, account_settings):
    user_id, _, _ = account_settings
    assert client.post(NOTIFICATION_URL, data={"notification_settings": "1", "budget_alerts_enabled": "y"}).status_code == 303
    assert notification_selections(client.get("/account")) == (True, False)
    assert client.get("/budget-periods").status_code == 200
    assert notification_selections(client.get("/account")) == (True, False)
    with app.app_context():
        preference = db.session.get(User, user_id).preference
        assert preference.budget_alerts_enabled is True and preference.payment_reminders_enabled is False


def test_notification_save_failure_rolls_back_and_can_retry(client, app, account_settings, monkeypatch):
    assert client.post(NOTIFICATION_URL, data={"notification_settings": "1", "payment_reminders_enabled": "y"}).status_code == 303
    choice = {"notification_settings": "1", "budget_alerts_enabled": "y"}

    def failed_commit():
        db.session.flush()
        raise SQLAlchemyError("Simulated failure after flushing both preferences")

    with monkeypatch.context() as patch:
        patch.setattr(db.session, "commit", failed_commit)
        response = client.post(f"{NOTIFICATION_URL}?lang=vi", data=choice)

    assert response.status_code == 503
    assert "Không thể lưu tùy chọn thông báo." in response.get_data(as_text=True)
    assert notification_selections(client.get("/account")) == (False, True)
    assert client.post(NOTIFICATION_URL, data=choice).status_code == 303
    assert notification_selections(client.get("/account")) == (True, False)


def test_notification_write_requires_authenticated_owner_and_valid_csrf(client, app, account_settings):
    user_id, _, _ = account_settings
    app.config["WTF_CSRF_ENABLED"] = True
    anonymous = app.test_client()
    anonymous_token = account_csrf_token(anonymous.get("/login"))
    data = {"notification_settings": "1", "budget_alerts_enabled": "y"}
    response = anonymous.post(NOTIFICATION_URL, data={**data, "csrf_token": anonymous_token})
    assert urlsplit(response.location).path == "/login"
    assert client.get(NOTIFICATION_URL).status_code == 405
    assert client.post(NOTIFICATION_URL, data=data).status_code == 400
    assert client.post(NOTIFICATION_URL, data={**data, "csrf_token": anonymous_token}).status_code == 400
    with app.app_context():
        assert db.session.get(User, user_id).preference is None
    html = client.get("/account").get_data(as_text=True)
    token = re.search(r'id="notifications-csrf-token"[^>]*\bvalue="([^"]+)"', html)[1]
    assert client.post(NOTIFICATION_URL, data={**data, "csrf_token": token}).status_code == 303
    assert notification_selections(client.get("/account")) == (True, False)
