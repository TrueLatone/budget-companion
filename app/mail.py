"""SMTP transport with explicit handling of retryable and unknown outcomes."""

from email.headerregistry import Address
import smtplib
import ssl
from urllib.parse import urlsplit


class MailConfigurationError(ValueError):
    pass


class DeliveryRejected(Exception):
    """The provider did not accept the message and a later run can retry."""


class DeliveryUncertain(Exception):
    """Acceptance could not be confirmed. Keep the delivery claim."""


class SMTPDelivery:
    def __init__(self, config):
        self.host = config.get("SMTP_HOST")
        self.security = config.get("SMTP_SECURITY", "starttls")
        self.username = config.get("SMTP_USERNAME")
        self.password = config.get("SMTP_PASSWORD")
        self.sender = config.get("SMTP_FROM")
        try:
            self.port = int(config.get("SMTP_PORT", 465 if self.security == "ssl" else 587))
            self.timeout = int(config.get("SMTP_TIMEOUT", 15))
            if not self.host or not Address(addr_spec=self.sender or "").domain:
                raise ValueError
            if not 1 <= self.port <= 65535 or self.timeout <= 0:
                raise ValueError
            if self.security not in ("starttls", "ssl", "plain"):
                raise ValueError
            if bool(self.username) != bool(self.password) or (self.username and self.security == "plain"):
                raise ValueError
        except (TypeError, ValueError):
            raise MailConfigurationError("Invalid payment reminder SMTP configuration.") from None

    def send(self, message):
        smtp = None
        try:
            try:
                options = {"port": self.port, "timeout": self.timeout}
                if self.security == "ssl":
                    smtp = smtplib.SMTP_SSL(self.host, context=ssl.create_default_context(), **options)
                else:
                    smtp = smtplib.SMTP(self.host, **options)
                if self.security == "starttls":
                    smtp.starttls(context=ssl.create_default_context())
                if self.username:
                    smtp.login(self.username, self.password)
            except (OSError, smtplib.SMTPException):
                raise DeliveryRejected from None

            try:
                smtp.send_message(message)
            except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused,
                    smtplib.SMTPDataError, smtplib.SMTPNotSupportedError, smtplib.SMTPHeloError):
                raise DeliveryRejected from None
            except (OSError, smtplib.SMTPException):
                raise DeliveryUncertain from None
        finally:
            if smtp is not None:
                try:
                    smtp.close()
                except OSError:
                    pass  # Closing the connection cannot change the SMTP DATA reply.


def public_application_url(config):
    value = config.get("APP_URL", "")
    try:
        url = urlsplit(value)
        if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
                or url.query or url.fragment or any(char.isspace() for char in value)):
            raise ValueError
        return value.rstrip("/")
    except (TypeError, ValueError):
        raise MailConfigurationError("Set PAYMENT_REMINDERS_APP_URL to the public application base URL.") from None
