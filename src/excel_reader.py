"""
excel_reader.py
----------------
Reads the input spreadsheet and turns each row into a clean recipient dict.
Does NOT validate email correctness — that's validator.py's job.
"""

import pandas as pd

REQUIRED_COLUMNS = ["Brand Name", "Contact Name", "Email Address"]
OPTIONAL_COLUMNS = ["Category", "Website", "City", "Notes"]
ALL_COLUMNS = REQUIRED_COLUMNS + OPTIONAL_COLUMNS


class ExcelReadError(Exception):
    pass


def read_recipients(path: str) -> list[dict]:
    """
    Reads an .xlsx file and returns a list of recipient dicts with
    normalized keys. Raises ExcelReadError on structural problems
    (corrupted file, missing required columns).
    """
    try:
        df = pd.read_excel(path, engine="openpyxl")
    except FileNotFoundError:
        raise ExcelReadError(f"File not found: {path}")
    except Exception as e:
        raise ExcelReadError(f"Could not read Excel file (is it corrupted?): {e}")

    df.columns = [str(c).strip() for c in df.columns]

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ExcelReadError(
            f"Spreadsheet is missing required column(s): {missing}. "
            f"Required columns: {REQUIRED_COLUMNS}"
        )

    # Drop fully blank rows
    df = df.dropna(how="all")

    recipients = []
    for _, row in df.iterrows():
        record = {}
        for col in ALL_COLUMNS:
            val = row[col] if col in df.columns else ""
            if pd.isna(val):
                val = ""
            record[col] = str(val).strip()
        recipients.append(record)

    return recipients
