"""
config.py
---------
Single place where all environment/config values are loaded.
No other file should call os.getenv() directly — this keeps the
credential surface area minimal and auditable in one spot.
"""

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


def _int_env(key: str, default: int) -> int:
    val = os.getenv(key)
    return int(val) if val else default


@dataclass(frozen=True)
class Settings:
    # ---- The ONLY credentials in the entire system ----
    zoho_email: str = os.getenv("ZOHO_EMAIL", "")
    zoho_app_password: str = os.getenv("ZOHO_APP_PASSWORD", "")

    # ---- SMTP connection (fixed, not credentials) ----
    smtp_host: str = "smtp.zoho.com"
    smtp_port: int = 465  # SSL

    # ---- Sending behavior ----
    daily_send_limit: int = _int_env("DAILY_SEND_LIMIT", 300)
    batch_size: int = _int_env("BATCH_SIZE", 25)
    min_delay_seconds: int = _int_env("MIN_DELAY_SECONDS", 25)
    max_delay_seconds: int = _int_env("MAX_DELAY_SECONDS", 70)
    batch_pause_seconds: int = _int_env("BATCH_PAUSE_SECONDS", 600)
    max_retries: int = _int_env("MAX_RETRIES", 2)

    # ---- Paths ----
    db_path: str = "logs/history.db"
    reports_dir: str = "reports"

    def validate(self):
        missing = []
        if not self.zoho_email:
            missing.append("ZOHO_EMAIL")
        if not self.zoho_app_password:
            missing.append("ZOHO_APP_PASSWORD")
        if missing:
            raise RuntimeError(
                f"Missing required environment variable(s): {', '.join(missing)}. "
                f"Copy .env.example to .env and fill them in."
            )
        if self.daily_send_limit > 500:
            raise RuntimeError(
                "DAILY_SEND_LIMIT > 500 is not recommended for Zoho Mail — "
                "this risks the account being throttled or flagged. Lower it in .env."
            )


settings = Settings()
