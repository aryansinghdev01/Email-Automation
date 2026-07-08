"""
CSV → Google Sheets Appender
Author: Aryan Singh
-------------------------------
Reads contacts from a prospects CSV and appends new rows
into the correct Google Sheet worksheet (deduped by email).

Usage:
    python3 append_to_sheet.py --domain data       # reads data_prospects.csv → "Data Engineer" sheet
    python3 append_to_sheet.py --domain product    # reads product_prospects.csv → "Product" sheet
"""

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import csv
import os
import sys
import argparse
from datetime import datetime

# ============================================================
# CONFIGURATION
# ============================================================

CREDENTIALS_FILE = "credentials.json"
SPREADSHEET_NAME = "Cold Outreach Tracker"

DOMAIN_CONFIG = {
    "data": {
        "csv_file":       "data_prospects.csv",
        "worksheet_name": "Data Engineer",
    },
    "product": {
        "csv_file":       "product_prospects.csv",
        "worksheet_name": "Product",
    },
}

# ============================================================
# HELPERS
# ============================================================

def connect_to_worksheet(worksheet_name: str):
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    creds  = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(creds)
    spreadsheet = client.open(SPREADSHEET_NAME)
    return spreadsheet.worksheet(worksheet_name)


def get_existing_emails(worksheet) -> set:
    """Return lowercase set of all emails already in column C."""
    all_values = worksheet.col_values(3)  # column C = Email
    return {v.strip().lower() for v in all_values[1:] if v.strip()}  # skip header


def ensure_source_header(worksheet):
    """Add 'Source' header to column E if not already present."""
    headers = worksheet.row_values(1)
    if len(headers) < 5 or headers[4].strip() == "":
        worksheet.update_cell(1, 5, "Source")
        print("📝 Added 'Source' column header to the sheet.")


def read_csv(csv_file: str) -> list[dict]:
    if not os.path.exists(csv_file):
        print(f"❌ CSV file not found: {csv_file}")
        print(f"   Run prospect_finder.py first to generate it.")
        sys.exit(1)
    with open(csv_file, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ============================================================
# MAIN
# ============================================================

def main():
    parser = argparse.ArgumentParser(description="Append CSV prospects to Google Sheet")
    parser.add_argument(
        "--domain",
        required=True,
        choices=["data", "product"],
        help="'data' or 'product'",
    )
    args = parser.parse_args()

    cfg            = DOMAIN_CONFIG[args.domain]
    csv_file       = cfg["csv_file"]
    worksheet_name = cfg["worksheet_name"]

    print(f"\n{'='*50}")
    print(f"  CSV → Google Sheets Appender")
    print(f"  CSV:   {csv_file}")
    print(f"  Sheet: {SPREADSHEET_NAME} → '{worksheet_name}'")
    print(f"{'='*50}\n")

    # Preflight
    if not os.path.exists(CREDENTIALS_FILE):
        print(f"❌ {CREDENTIALS_FILE} not found.")
        sys.exit(1)

    # Connect
    print("📊 Connecting to Google Sheet...")
    try:
        worksheet = connect_to_worksheet(worksheet_name)
    except gspread.exceptions.SpreadsheetNotFound:
        print(f"❌ Spreadsheet '{SPREADSHEET_NAME}' not found.")
        sys.exit(1)
    except gspread.exceptions.WorksheetNotFound:
        print(f"❌ Worksheet '{worksheet_name}' not found.")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Connection error: {e}")
        sys.exit(1)

    # Ensure Source column header exists
    ensure_source_header(worksheet)

    # Load existing emails to prevent duplicates
    existing_emails = get_existing_emails(worksheet)
    print(f"🔒 {len(existing_emails)} emails already in the sheet (will skip duplicates).\n")

    # Read CSV
    contacts = read_csv(csv_file)
    print(f"📋 {len(contacts)} contacts found in {csv_file}.\n")

    added   = 0
    skipped = 0

    for row in contacts:
        company = str(row.get("Company Name", "")).strip()
        hr_name = str(row.get("HR Name", "")).strip()
        email   = str(row.get("Email", "")).strip()

        if not company or not hr_name or not email:
            skipped += 1
            continue

        if email.lower() in existing_emails:
            print(f"🔁 Skipped (duplicate): {email}")
            skipped += 1
            continue

        # Append row: Company Name | HR Name | Email | Status (blank) | Source
        worksheet.append_row([company, hr_name, email, "", "AI - Unverified"],
                              value_input_option="RAW")
        existing_emails.add(email.lower())
        print(f"✅ Added: {hr_name} — {company} ({email})")
        added += 1

    print(f"\n{'='*50}")
    print(f"✅ Added:   {added} new rows to '{worksheet_name}'")
    print(f"🔁 Skipped: {skipped} (duplicates or missing fields)")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    main()
