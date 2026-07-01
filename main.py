"""
main.py
--------
CLI entry point.

Usage:
  python main.py --excel data/recipients.xlsx --template data/template.txt --name "Startup Outreach - June"
  python main.py --excel data/recipients.xlsx --template data/template.txt --name "Test Run" --dry-run
"""

import argparse
from src.campaign_manager import CampaignManager


def main():
    parser = argparse.ArgumentParser(description="Zoho Mail cold outreach campaign runner")
    parser.add_argument("--excel", required=True, help="Path to recipients .xlsx file")
    parser.add_argument("--template", required=True, help="Path to email template .txt file")
    parser.add_argument("--name", required=True, help="Campaign name (for logs/reports)")
    parser.add_argument("--dry-run", action="store_true",
                         help="Validate and preview only — sends nothing")
    args = parser.parse_args()

    manager = CampaignManager(
        excel_path=args.excel,
        template_path=args.template,
        campaign_name=args.name,
        dry_run=args.dry_run,
    )
    manager.run()


if __name__ == "__main__":
    main()
