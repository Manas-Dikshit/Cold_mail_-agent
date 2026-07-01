"""
campaign_manager.py
---------------------
Ties every module together and owns the "don't get flagged as spam"
pacing logic:

  - Hard daily cap (settings.daily_send_limit), checked against what's
    already been sent today across ALL campaigns (via HistoryLog), so
    running the script twice in one day can't blow past the limit.
  - Randomized delay between individual sends (looks human, not scripted).
  - Longer cooldown pause after every `batch_size` emails.
  - Resumable: if interrupted, re-running the same campaign name will
    skip anything already logged as 'sent' for that recipient globally.
"""

import random
import time

from config import settings
from src.excel_reader import read_recipients, ExcelReadError
from src.validator import clean_recipient_list
from src.template_engine import EmailTemplate, TemplateError
from src.mail_service import MailService, MailServiceError
from src.logger import HistoryLog
from src.reporter import generate_report


class CampaignManager:
    def __init__(self, excel_path: str, template_path: str, campaign_name: str,
                 dry_run: bool = False):
        self.excel_path = excel_path
        self.template_path = template_path
        self.campaign_name = campaign_name
        self.dry_run = dry_run
        self.history = HistoryLog(settings.db_path)

    def run(self):
        settings.validate()

        print(f"[1/5] Reading spreadsheet: {self.excel_path}")
        try:
            raw_recipients = read_recipients(self.excel_path)
        except ExcelReadError as e:
            print(f"ERROR: {e}")
            return

        print(f"[2/5] Loading template: {self.template_path}")
        try:
            template = EmailTemplate.load(self.template_path)
        except TemplateError as e:
            print(f"ERROR: {e}")
            return

        print("[3/5] Validating & deduplicating recipients...")
        already_contacted = self.history.get_already_contacted()
        clean, skipped = clean_recipient_list(raw_recipients, already_contacted)
        print(f"       Clean: {len(clean)}  |  Skipped: {len(skipped)}")

        already_sent_today = self.history.sent_today_count()
        remaining_quota = max(0, settings.daily_send_limit - already_sent_today)
        if remaining_quota == 0:
            print(f"ERROR: Daily send limit ({settings.daily_send_limit}) already "
                  f"reached today. Run again tomorrow, or raise DAILY_SEND_LIMIT "
                  f"in .env if you're confident your domain can handle more.")
            return

        to_send = clean[:remaining_quota]
        deferred = clean[remaining_quota:]
        if deferred:
            print(f"       {len(deferred)} recipients deferred to a future run "
                  f"(daily cap: {settings.daily_send_limit}, already sent today: "
                  f"{already_sent_today})")

        campaign_id = self.history.start_campaign(self.campaign_name)
        print(f"[4/5] Starting campaign '{self.campaign_name}' (ID: {campaign_id})")
        print(f"       Sending {len(to_send)} emails "
              f"({'DRY RUN — nothing will actually be sent' if self.dry_run else 'LIVE'})")

        start_time = time.time()

        # Log skips up front so the report captures them
        for rec in skipped:
            self.history.record(campaign_id, rec, status="skipped",
                                 error_message=rec.get("skip_reason", ""))

        if self.dry_run:
            self._dry_run_preview(to_send, template)
        else:
            self._send_all(campaign_id, to_send, template)

        elapsed = time.time() - start_time
        stats = self.history.campaign_stats(campaign_id)
        failures = self.history.get_campaign_failures(campaign_id)

        print("[5/5] Generating report...")
        report = generate_report(
            campaign_id=campaign_id,
            campaign_name=self.campaign_name,
            stats=stats,
            failures=failures,
            skipped=skipped,
            total_processed=len(raw_recipients),
            execution_seconds=elapsed,
            reports_dir=settings.reports_dir,
        )
        print("\n" + report)

    def _dry_run_preview(self, recipients: list[dict], template: EmailTemplate):
        for i, rec in enumerate(recipients[:3], 1):
            subject, body = template.render(rec)
            print(f"\n--- Preview {i} ---\nTo: {rec['Email Address']}\n"
                  f"Subject: {subject}\n\n{body}\n")
        if len(recipients) > 3:
            print(f"... and {len(recipients) - 3} more would be sent.")

    def _send_all(self, campaign_id: str, recipients: list[dict], template: EmailTemplate):
        with MailService() as mailer:
            for i, rec in enumerate(recipients, 1):
                subject, body = template.render(rec)
                try:
                    mailer.send(rec["Email Address"], subject, body)
                    self.history.record(campaign_id, rec, status="sent", subject=subject)
                    print(f"  [{i}/{len(recipients)}] Sent -> {rec['Email Address']}")
                except MailServiceError as e:
                    self.history.record(campaign_id, rec, status="failed",
                                         subject=subject, error_message=str(e))
                    print(f"  [{i}/{len(recipients)}] FAILED -> {rec['Email Address']}: {e}")

                # Pacing: batch cooldown, else randomized human-like delay
                if i < len(recipients):
                    if i % settings.batch_size == 0:
                        print(f"  -- batch cooldown: sleeping {settings.batch_pause_seconds}s --")
                        time.sleep(settings.batch_pause_seconds)
                    else:
                        delay = random.randint(settings.min_delay_seconds, settings.max_delay_seconds)
                        time.sleep(delay)
