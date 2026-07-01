"""
template_engine.py
-------------------
Loads a template file and renders it per-recipient.

Template file format (plain text):
  Line 1:  Subject: <subject line, supports placeholders too>
  Blank line
  Rest:    Email body, with {{Placeholder}} tokens

Supported placeholders map directly to spreadsheet columns:
  {{BrandName}}, {{ContactName}}, {{Category}}, {{Website}}, {{City}}
"""

import re

PLACEHOLDER_MAP = {
    "BrandName": "Brand Name",
    "ContactName": "Contact Name",
    "Category": "Category",
    "Website": "Website",
    "City": "City",
}

PLACEHOLDER_PATTERN = re.compile(r"\{\{(\w+)\}\}")


class TemplateError(Exception):
    pass


class EmailTemplate:
    def __init__(self, subject_template: str, body_template: str):
        self.subject_template = subject_template
        self.body_template = body_template

    @classmethod
    def load(cls, path: str) -> "EmailTemplate":
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        except FileNotFoundError:
            raise TemplateError(f"Template file not found: {path}")

        if not content.startswith("Subject:"):
            raise TemplateError(
                "Template must start with a 'Subject: ...' line, followed by "
                "a blank line, then the email body."
            )

        first_line, _, rest = content.partition("\n")
        subject = first_line[len("Subject:"):].strip()
        body = rest.lstrip("\n")

        if not subject or not body.strip():
            raise TemplateError("Template subject or body is empty.")

        return cls(subject, body)

    def _fill(self, text: str, recipient: dict) -> str:
        def replace(match):
            placeholder = match.group(1)
            column = PLACEHOLDER_MAP.get(placeholder)
            if column is None:
                raise TemplateError(f"Unknown placeholder: {{{{{placeholder}}}}}")
            value = recipient.get(column, "")
            return value if value else f"[{placeholder} missing]"

        return PLACEHOLDER_PATTERN.sub(replace, text)

    def render(self, recipient: dict) -> tuple[str, str]:
        """Returns (subject, body) rendered for one recipient."""
        subject = self._fill(self.subject_template, recipient)
        body = self._fill(self.body_template, recipient)
        return subject, body
