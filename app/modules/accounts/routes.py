from urllib.parse import urlsplit

from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import csrf
from app.i18n import get_ui_language, translate
from app.modules.accounts.auth import login_required
from app.modules.accounts.forms import LoginForm, LogoutForm, NotificationPreferencesForm, ProfileForm, RegistrationForm
from app.modules.accounts.services import (
    DuplicateEmailError,
    IncorrectCurrentPasswordError,
    authenticate_user,
    register_user,
    save_notification_preferences,
    save_profile,
)

bp = Blueprint("accounts", __name__)


def _profile_form(**kwargs):
    user = g.current_user
    preference = user.preference
    preferred_plan = preference.preferred_plan_type if preference else None
    return ProfileForm(email=user.email, preferred_plan_type=preferred_plan or ProfileForm.NO_PREFERENCE, **kwargs)


@bp.route("/account", methods=("GET", "POST"))
@login_required
def index():
    form = _profile_form()
    status = 200
    if form.validate_on_submit():
        choice = form.preferred_plan_type.data
        try:
            save_profile(g.current_user, form.email.data, None if choice == form.NO_PREFERENCE else choice,
                         form.current_password.data)
        except IncorrectCurrentPasswordError:
            form.current_password.errors.append(translate("account_incorrect_password"))
        except DuplicateEmailError:
            form.email.errors.append(translate("register_duplicate_email"))
        except SQLAlchemyError as error:
            current_app.logger.warning("Account profile save failed (%s)", type(error).__name__)
            flash(translate("account_save_failed"), "warning")
            status = 503
        else:
            flash(translate("account_saved"), "success")
            return redirect(url_for("accounts.index", lang=get_ui_language()), code=303)

    return _render_account(form, NotificationPreferencesForm(formdata=None, obj=g.current_user.preference), status)


@bp.post("/account/notification-preferences")
@login_required
def notification_preferences():
    form = NotificationPreferencesForm(formdata=request.form)
    status = 400
    if form.validate_submission(request.form):
        try:
            save_notification_preferences(
                g.current_user,
                budget_alerts_enabled=form.budget_alerts_enabled.data,
                payment_reminders_enabled=form.payment_reminders_enabled.data,
                email_reminders_enabled=form.email_reminders_enabled.data,
                email_reminder_locale=get_ui_language(),
            )
        except SQLAlchemyError as error:
            current_app.logger.warning("Notification preferences save failed (%s)", type(error).__name__)
            flash(translate("account_notification_save_failed"), "notification-warning")
            status = 503
        else:
            flash(translate("account_notifications_saved"), "notification-success")
            return redirect(url_for("accounts.index", lang=get_ui_language(), _anchor="account-notification-preferences"), code=303)

    return _render_account(_profile_form(formdata=None), form, status)


def _render_account(form, notification_form, status):
    return render_template(
        "accounts/account.html",
        form=form,
        notification_form=notification_form,
        logout_form=LogoutForm(),
    ), status


@bp.route("/register", methods=("GET", "POST"))
def register():
    if g.current_user is not None:
        return redirect(url_for("accounts.index"))

    form = RegistrationForm()
    if form.validate_on_submit():
        try:
            register_user(form.email.data, form.password.data)
        except DuplicateEmailError:
            form.email.errors.append(translate("register_duplicate_email"))
        else:
            flash(translate("register_success"), "success")
            return redirect(url_for("accounts.login"))

    return render_template("accounts/register.html", form=form)


@bp.route("/login", methods=("GET", "POST"))
def login():
    if g.current_user is not None:
        return redirect(url_for("accounts.index"))

    form = LoginForm()
    if form.validate_on_submit():
        user = authenticate_user(form.email.data, form.password.data)
        if user is None:
            form.password.errors.append(translate("login_invalid_credentials"))
        else:
            session.clear()
            session["user_id"] = str(user.id)
            session.permanent = bool(form.remember.data)

            next_url = request.args.get("next")
            if _is_safe_local_url(next_url):
                return redirect(next_url)
            return redirect(url_for("accounts.index"))

    return render_template("accounts/login.html", form=form)


@bp.post("/logout")
@csrf.exempt
def logout():
    login_url = url_for("accounts.login", lang=get_ui_language())
    # With no authenticated session, redirect without issuing a replacement session cookie.
    if g.current_user is None:
        return redirect(login_url)
    if current_app.config["WTF_CSRF_ENABLED"]:
        csrf.protect()
    session.clear()
    flash(translate("logout_success"), "success")
    return redirect(login_url)


def _is_safe_local_url(target):
    if not target:
        return False
    parsed = urlsplit(target)
    return (
        not parsed.scheme
        and not parsed.netloc
        and target.startswith("/")
        and not target.startswith("//")
        and "\\" not in target
    )
