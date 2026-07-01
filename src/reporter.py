"""
reporter.py
------------
Generates a human-readable campaign report (console + saved .txt file).
"""

import os
from datetime import datetime, timezone


def generate_report(campaign_id: str, campaign_name: str, stats: dict,
                     failures: list[dict], skipped: list[dict],
                     total_processed: int, execution_seconds: float,
                     reports_dir: str) -> str:
    sent = stats.get("sent", 0)
    failed = stats.get("failed", 0)
    skipped_count = len(skipped)
    success_rate = (sent / total_processed * 100) if total_processed else 0
    minutes = execution_seconds / 60

    lines = [
        "=" * 60,
        f"CAMPAIGN REPORT: {campaign_name}",
        "=" * 60,
        f"Campaign ID        : {campaign_id}",
        f"Generated At       : {datetime.now(timezone.utc).isoformat()}",
        "-" * 60,
        f"Emails Processed   : {total_processed}",
        f"Successfully Sent  : {sent}",
        f"Failed             : {failed}",
        f"Skipped            : {skipped_count}",
        f"Success Rate       : {success_rate:.1f}%",
        f"Execution Time     : {minutes:.1f} minutes",
        "-" * 60,
    ]

    if failures:
        lines.append("FAILURES:")
        for f in failures[:50]:
            lines.append(f"  - {f.get('email')}: {f.get('error_message')}")
        if len(failures) > 50:
            lines.append(f"  ... and {len(failures) - 50} more (see history.db)")
        lines.append("-" * 60)

    if skipped:
        lines.append("SKIP REASONS (sample):")
        reason_counts = {}
        for s in skipped:
            reason = s.get("skip_reason", "unknown")
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
        for reason, count in sorted(reason_counts.items(), key=lambda x: -x[1]):
            lines.append(f"  - {reason}: {count}")
        lines.append("-" * 60)

    report_text = "\n".join(lines)

    os.makedirs(reports_dir, exist_ok=True)
    report_path = os.path.join(reports_dir, f"report_{campaign_id}.txt")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_text)

    return report_text
