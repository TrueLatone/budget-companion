from wtforms import BooleanField, EmailField, PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, InputRequired, Length, ValidationError

from app.forms import LocalizedForm
from app.i18n import translate


def _normalize_email(value):
    return value.strip().lower() if value else value


class RegistrationForm(LocalizedForm):
    label_keys = {
        "email": "form_email",
        "password": "form_password",
        "confirm_password": "form_confirm_password",
        "submit": "register_submit",
    }

    email = StringField(
        "Email",
        validators=[DataRequired(), Email(), Length(max=320)],
        filters=[_normalize_email],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=8, max=128)],
    )
    confirm_password = PasswordField(
        "Confirm password",
        validators=[DataRequired(), EqualTo("password")],
    )
    submit = SubmitField("Create account")


class LoginForm(LocalizedForm):
    label_keys = {
        "email": "form_email",
        "password": "form_password",
        "remember": "login_remember",
        "submit": "login_submit",
    }

    email = StringField(
        "Email",
        validators=[DataRequired(), Email(), Length(max=320)],
        filters=[_normalize_email],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(max=128)],
    )
    remember = BooleanField("Keep me signed in")
    submit = SubmitField("Sign in")


class LogoutForm(LocalizedForm):
    label_keys = {"submit": "logout_submit"}

    submit = SubmitField("Sign out")


class ProfileForm(LocalizedForm):
    NO_PREFERENCE = "NONE"
    label_keys = {
        "email": "form_email",
        "current_password": "account_current_password",
        "preferred_plan_type": "account_preferred_plan",
        "submit": "account_save_changes",
    }

    email = EmailField(
        "Email", validators=[DataRequired(), Email(), Length(max=320)], filters=[_normalize_email],
    )
    current_password = PasswordField("Current password", validators=[Length(max=128)])
    preferred_plan_type = SelectField("Preferred budget plan", validators=[InputRequired()], validate_choice=False)
    submit = SubmitField("Save changes")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.preferred_plan_type.choices = [(self.NO_PREFERENCE, translate("account_no_preference"))]
        self.preferred_plan_type.choices.extend(
            (code, translate(f"plan_{code}")) for code in ("SAVING", "BALANCED", "LIFESTYLE", "MANUAL")
        )

    def validate_preferred_plan_type(self, field):
        if field.data not in dict(field.choices):
            raise ValidationError(translate("account_invalid_plan"))
