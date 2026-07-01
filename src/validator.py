"""
validator.py
-------------
Filters out anything that would either (a) bounce, or (b) look like a
spam-trap / low-quality target — both of which hurt sender reputation
far more than sending fewer, cleaner emails does.

Deliberately does NOT do live SMTP "RCPT TO" probing against recipient
mail servers. That technique (often sold as "email verification") makes
repeated unsolicited connections to thousands of mail servers from your
own IP/domain, which itself is a common trigger for getting your sending
domain blocklisted — the exact opposite of what we want. Instead we rely on:

  1. RFC syntax validation
  2. DNS MX record lookup (does the domain even receive mail?)
  3. Disposable/throwaway domain blocklist
  4. Optional role-account filtering (info@, admin@, noreply@ — these are
     frequently spam-trap seeded and rarely read by a human)

If you need higher confidence than this, plug a third-party bulk
verification API (ZeroBounce, NeverBounce, etc.) into `external_verify()`
below — deliberately left as a no-op so no extra credential is required
unless you choose to add one.
"""

import re
from email_validator import validate_email, EmailNotValidError

# Small built-in blocklist of common disposable-email domains.
# Extend by editing this set — no config file/credential needed.
DISPOSABLE_DOMAINS = {
    "mailinator.com", "10minutemail.com", "guerrillamail.com",
    "tempmail.com", "yopmail.com", "trashmail.com", "throwawaymail.com",
    "getnada.com", "fakeinbox.com", "sharklasers.com",
}

ROLE_ACCOUNT_PREFIXES = {
    "info", "admin", "support", "sales", "noreply", "no-reply",
    "webmaster", "postmaster", "abuse", "contact", "newsletter",
}


def external_verify(email: str) -> bool | None:
    """
    Hook for an optional third-party verification API.
    Return True/False if you wire one up, or None to skip (default).
    Left as a no-op so the system needs zero extra credentials by default.
    """
    return None


def _is_disposable(domain: str) -> bool:
    return domain.lower() in DISPOSABLE_DOMAINS


def _is_role_account(local_part: str) -> bool:
    return local_part.lower() in ROLE_ACCOUNT_PREFIXES


class ValidationResult:
    def __init__(self, valid: bool, reason: str = ""):
        self.valid = valid
        self.reason = reason


def validate_recipient_email(email: str, skip_role_accounts: bool = True) -> ValidationResult:
    if not email:
        return ValidationResult(False, "blank email")

    try:
        result = validate_email(email, check_deliverability=True)
        normalized = result.normalized
    except EmailNotValidError as e:
        return ValidationResult(False, f"invalid format/domain: {e}")

    local_part, domain = normalized.split("@", 1)

    if _is_disposable(domain):
        return ValidationResult(False, "disposable email domain")

    if skip_role_accounts and _is_role_account(local_part):
        return ValidationResult(False, "role-based account (low engagement risk)")

    ext = external_verify(normalized)
    if ext is False:
        return ValidationResult(False, "failed external verification")

    return ValidationResult(True)


def clean_recipient_list(recipients: list[dict], already_contacted: set[str]) -> tuple[list[dict], list[dict]]:
    """
    Runs the full pipeline: mandatory fields -> blank/format -> dedupe
    within file -> dedupe against permanent history.

    Returns (clean_list, skipped_list) where each skipped item carries a
    'skip_reason' key for the report.
    """
    clean = []
    skipped = []
    seen_in_file = set()

    for r in recipients:
        email_raw = r.get("Email Address", "").strip()
        email_lower = email_raw.lower()

        if not r.get("Brand Name") or not r.get("Contact Name") or not email_raw:
            r["skip_reason"] = "missing mandatory field"
            skipped.append(r)
            continue

        if email_lower in seen_in_file:
            r["skip_reason"] = "duplicate within this file"
            skipped.append(r)
            continue

        if email_lower in already_contacted:
            r["skip_reason"] = "already contacted previously"
            skipped.append(r)
            continue

        v = validate_recipient_email(email_raw)
        if not v.valid:
            r["skip_reason"] = v.reason
            skipped.append(r)
            continue

        seen_in_file.add(email_lower)
        clean.append(r)

    return clean, skipped
