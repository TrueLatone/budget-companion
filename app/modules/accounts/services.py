from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import User, UserPreference


class DuplicateEmailError(ValueError):
    """Raised when a normalized email already belongs to an account."""


class IncorrectCurrentPasswordError(ValueError):
    """Raised when an email change lacks valid current credentials."""


def normalize_email(email):
    return email.strip().lower()


def register_user(email, password):
    user = User(
        email=normalize_email(email),
        password_hash=generate_password_hash(password),
    )
    db.session.add(user)

    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise DuplicateEmailError from exc

    return user


def authenticate_user(email, password):
    normalized_email = normalize_email(email)
    user = db.session.scalar(db.select(User).where(User.email == normalized_email))

    if user is None or not user.is_active:
        return None
    if not check_password_hash(user.password_hash, password):
        return None
    return user


def save_profile(user, email, preferred_plan_type, current_password):
    email = normalize_email(email)
    email_changed = email != user.email
    if email_changed and not check_password_hash(user.password_hash, current_password or ""):
        raise IncorrectCurrentPasswordError

    user_id = user.id
    try:
        preference = user.preference
        user.email = email
        if preference is not None:
            preference.preferred_plan_type = preferred_plan_type
        elif preferred_plan_type is not None:
            user.preference = UserPreference(preferred_plan_type=preferred_plan_type)
        db.session.commit()
    except SQLAlchemyError as error:
        db.session.rollback()
        if email_changed and isinstance(error, IntegrityError):
            existing = db.session.scalar(db.select(User.id).where(User.email == email, User.id != user_id))
            if existing is not None:
                raise DuplicateEmailError from error
        raise


def save_notification_preferences(
    user, *, budget_alerts_enabled, payment_reminders_enabled, email_reminders_enabled, email_reminder_locale,
):
    try:
        preference = user.preference
        if preference is None:
            preference = user.preference = UserPreference()
        preference.budget_alerts_enabled = budget_alerts_enabled
        preference.payment_reminders_enabled = payment_reminders_enabled
        preference.email_reminders_enabled = email_reminders_enabled
        preference.email_reminder_locale = email_reminder_locale
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise
