"""
mail_service.py
-----------------
Handles the actual SMTP connection to Zoho Mail and sending.
Uses ONE credential pair (email + app password) from config.settings.
Keeps a single persistent SMTP connection open for the whole run
instead of reconnecting per email (fewer auth events = less suspicious
to Zoho's own abuse detection, and much faster).
"""

import smtplib
import ssl
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from config import settings


class MailServiceError(Exception):
    pass


class MailService:
    def __init__(self):
        self._conn: smtplib.SMTP_SSL | None = None

    def connect(self):
        context = ssl.create_default_context()
        try:
            self._conn = smtplib.SMTP_SSL(
                settings.smtp_host, settings.smtp_port, context=context, timeout=30
            )
            self._conn.login(settings.zoho_email, settings.zoho_app_password)
        except smtplib.SMTPAuthenticationError as e:
            raise MailServiceError(
                f"Zoho authentication failed. Double-check ZOHO_EMAIL and "
                f"ZOHO_APP_PASSWORD (must be an app password, not your login "
                f"password). Details: {e}"
            )
        except Exception as e:
            raise MailServiceError(f"Could not connect to Zoho SMTP: {e}")

    def disconnect(self):
        if self._conn:
            try:
                self._conn.quit()
            except Exception:
                pass
            self._conn = None

    def _ensure_connected(self):
        if self._conn is None:
            self.connect()

    def send(self, to_email: str, subject: str, body: str) -> None:
        """
        Sends one email. Retries transient failures up to settings.max_retries,
        with a reconnect in between (handles connections dropped by the server
        during long-running batch sends).
        """
        self._ensure_connected()

        msg = MIMEMultipart()
        msg["From"] = settings.zoho_email
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        attempt = 0
        last_error = None
        while attempt <= settings.max_retries:
            try:
                self._conn.sendmail(settings.zoho_email, [to_email], msg.as_string())
                return
            except (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError, ConnectionError) as e:
                last_error = e
                self.disconnect()
                time.sleep(5)
                self.connect()
                attempt += 1
            except smtplib.SMTPRecipientsRefused as e:
                # Not transient — the mailbox rejected the recipient outright.
                raise MailServiceError(f"Recipient refused: {e}")
            except Exception as e:
                last_error = e
                attempt += 1
                time.sleep(5)

        raise MailServiceError(f"Failed after {settings.max_retries} retries: {last_error}")

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()
