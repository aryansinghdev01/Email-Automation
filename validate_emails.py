# pip install gspread oauth2client dnspython

import gspread
from oauth2client.service_account import ServiceAccountCredentials
import dns.resolver
import re
import time
import argparse

CREDENTIALS_FILE = "credentials.json"
SPREADSHEET_NAME = "Cold Outreach Tracker"
WORKSHEET_NAME   = "Product"

ROLE_PREFIXES = {
    "info", "hr", "hiring", "careers", "jobs", "support", "contact",
    "team", "recruitment", "talent", "people", "admin", "sales",
    "help", "no-reply", "noreply"
}

EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$')


def connect_to_sheet():
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive"
    ]
    creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(creds)
    return client.open(SPREADSHEET_NAME).worksheet(WORKSHEET_NAME)


def validate_email(email):
    if not EMAIL_REGEX.match(email):
        return ("Invalid", "Bad syntax")

    local, domain = email.rsplit("@", 1)
    is_role = local.lower() in ROLE_PREFIXES

    try:
        records = dns.resolver.resolve(domain, "MX", lifetime=5)
        if not records:
            return ("Invalid", "No MX record — domain can't receive mail")
    except dns.resolver.NXDOMAIN:
        return ("Invalid", "Domain does not exist")
    except dns.resolver.NoAnswer:
        return ("Invalid", "No MX record — domain can't receive mail")
    except (dns.resolver.Timeout, dns.exception.DNSException):
        return ("Unknown", "DNS lookup failed")

    if is_role:
        return ("Role", "Role-based address — review manually")

    return ("Valid", "OK")


def parse_args():
    parser = argparse.ArgumentParser(description="Validate emails in the Product Google Sheet")
    parser.add_argument("--limit", type=int, default=None,
                        help="Only validate the first N rows")
    return parser.parse_args()


def main():
    args = parse_args()

    print("📊 Connecting to sheet...")
    worksheet = connect_to_sheet()

    all_records = worksheet.get_all_records()
    rows_to_process = all_records[:args.limit] if args.limit else all_records
    print(f"📋 {len(rows_to_process)} rows to validate.\n")

    sheet_updates = [{"range": "E1", "values": [["Email Valid"]]}]

    valid_count    = 0
    invalid_count  = 0
    role_count     = 0
    unknown_count  = 0
    no_email_count = 0

    for idx, row in enumerate(rows_to_process):
        sheet_row = idx + 2
        email = str(row.get("Email", "")).strip()

        if not email:
            sheet_updates.append({"range": f"E{sheet_row}", "values": [["No email"]]})
            print(f"Row {sheet_row}: (empty) → No email")
            no_email_count += 1
            continue

        status, reason = validate_email(email)
        sheet_updates.append({"range": f"E{sheet_row}", "values": [[f"{status} — {reason}"]]})
        print(f"Row {sheet_row}: {email} → {status} ({reason})")

        if status == "Valid":
            valid_count += 1
        elif status == "Invalid":
            invalid_count += 1
        elif status == "Role":
            role_count += 1
        elif status == "Unknown":
            unknown_count += 1

        time.sleep(0.1)

    worksheet.batch_update(sheet_updates)
    print(f"\n📝 Results written to column E ({len(sheet_updates) - 1} rows + header).")

    total = len(rows_to_process)
    bounce_risk = (invalid_count / total * 100) if total > 0 else 0

    print("\n" + "=" * 50)
    print(f"Total rows:      {total}")
    print(f"✅ Valid:        {valid_count}")
    print(f"❌ Invalid:      {invalid_count}")
    print(f"⚠️  Role-based:  {role_count}")
    print(f"❓ Unknown:      {unknown_count}")
    print(f"➖ No email:     {no_email_count}")
    print(f"\nEstimated bounce risk: {bounce_risk:.1f}%")
    if invalid_count > 0:
        print(f"\n⚠️  Delete the {invalid_count} Invalid rows before sending.")
    else:
        print("\n✅ No invalid emails found. Safe to send.")
    print("=" * 50)


if __name__ == "__main__":
    main()
