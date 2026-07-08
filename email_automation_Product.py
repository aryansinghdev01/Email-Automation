import gspread
from oauth2client.service_account import ServiceAccountCredentials
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
import time
import random
import argparse
from datetime import datetime
import os
import sys

CREDENTIALS_FILE = "credentials.json"
SPREADSHEET_NAME = "Cold Outreach Tracker"
WORKSHEET_NAME   = "Product"

SENDER_EMAIL = "aryansingh.dev01@gmail.com"
APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")

RESUME_FILE = "aryan_resume_Product.pdf"

MAX_EMAILS_PER_RUN = 20
MIN_DELAY_SECONDS  = 30
MAX_DELAY_SECONDS  = 60


def get_email_subject(company_name):
    return f"Exploring product roles at {company_name} — Aryan Singh"


def get_email_body(hr_name, company_name):
    first_name = hr_name.strip().split()[0] if hr_name.strip() else "there"
    if first_name.lower() in {"hr", "hiring", "team", "recruitment", "talent", "careers", "people"}:
        first_name = "there"

    body = f"""Hi,

I'm reaching out about any open or upcoming Product Analyst, Product Manager, or APM roles at {company_name}.

Quick context: I spent the last year as a Software Developer (Data Engineering & Analytics) at Mylo, a D2C e-commerce startup — building funnels, cohort models, and dashboards that directly influenced product roadmap and marketing decisions. I realized I wanted to own the product thinking behind that work, not just measure it, so I'm now in the NextLeap PM Fellowship to formalize the transition.

What I'd bring:
- Designed an 11-step conversion funnel (DAU → order) segmented across 5 dimensions — used by the product team for drop-off analysis, experiments, and feature prioritization
- Built an LTV cohort framework (250+ metrics, 0–24 month windows) that surfaced acquisition channel performance and informed marketing budget reallocation
- Analyzed repeat purchase patterns, revealing 60%+ of repeats stayed within the same category — insight used to redesign cross-sell and recommendation strategies
- Automated daily reporting (Python, GCP) — replaced 2+ hours/day of manual work with real-time dashboards for leadership

I'm comfortable with SQL, Python, funnel/cohort analysis, and translating data into product decisions. Resume attached.

If there's a fit, I'd love to chat — and if not, a referral to the right person would mean a lot.

Thanks for your time,
Aryan Singh
aryansingh.dev01@gmail.com
+91-7652008309 | linkedin.com/in/aryan-singh1310"""

    return body


def parse_args():
    parser = argparse.ArgumentParser(description="Product roles cold outreach bot")
    parser.add_argument("--limit", type=int, default=None,
                        help="Max emails to send this run (overrides MAX_EMAILS_PER_RUN)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview who would be emailed without sending or updating the sheet")
    return parser.parse_args()


def connect_to_sheet():
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive"
    ]
    creds = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(creds)
    return client.open(SPREADSHEET_NAME).worksheet(WORKSHEET_NAME)


def send_email(to_email, subject, body, resume_path):
    msg = MIMEMultipart()
    msg["From"] = SENDER_EMAIL
    msg["To"]   = to_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    with open(resume_path, "rb") as f:
        attachment = MIMEApplication(f.read(), _subtype="pdf")
        attachment.add_header("Content-Disposition", "attachment",
                              filename=os.path.basename(resume_path))
        msg.attach(attachment)

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(SENDER_EMAIL, APP_PASSWORD)
        server.send_message(msg)


def main():
    args    = parse_args()
    limit   = args.limit if args.limit is not None else MAX_EMAILS_PER_RUN
    dry_run = args.dry_run

    if dry_run:
        print("🔍 DRY RUN — no emails will be sent, sheet will not be updated.\n")

    if not os.path.exists(CREDENTIALS_FILE):
        print(f"❌ Credentials file not found: {CREDENTIALS_FILE}")
        sys.exit(1)

    if not dry_run:
        if not os.path.exists(RESUME_FILE):
            print(f"❌ Resume file not found: {RESUME_FILE}")
            sys.exit(1)
        if not APP_PASSWORD:
            print("❌ GMAIL_APP_PASSWORD environment variable not set.")
            print("   Run: export GMAIL_APP_PASSWORD='your 16-char app password'")
            sys.exit(1)

    print(f"📊 Connecting to '{WORKSHEET_NAME}' worksheet...")
    try:
        worksheet = connect_to_sheet()
    except gspread.exceptions.SpreadsheetNotFound:
        print(f"❌ Spreadsheet '{SPREADSHEET_NAME}' not found.")
        sys.exit(1)
    except gspread.exceptions.WorksheetNotFound:
        print(f"❌ Worksheet '{WORKSHEET_NAME}' not found inside '{SPREADSHEET_NAME}'.")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Failed to connect to Google Sheets: {e}")
        sys.exit(1)

    all_records = worksheet.get_all_records()
    print(f"📋 Found {len(all_records)} rows in the sheet.\n")

    already_emailed = set()
    for row in all_records:
        row_email  = str(row.get("Email", "")).strip().lower()
        row_status = str(row.get("Status", "")).strip()
        if row_email and row_status.startswith("Sent"):
            already_emailed.add(row_email)

    print(f"🔒 {len(already_emailed)} unique emails already sent in previous runs.\n")

    sent_count    = 0
    failed_count  = 0
    skipped_dupes = 0
    sheet_updates = []

    for idx, row in enumerate(all_records):
        sheet_row    = idx + 2
        company_name = str(row.get("Company Name", "")).strip()
        hr_name      = str(row.get("HR Name", "")).strip()
        email        = str(row.get("Email", "")).strip()
        email_lower  = email.lower()
        status       = str(row.get("Status", "")).strip()

        if status.startswith("Sent"):
            continue

        if not email or not company_name or not hr_name:
            print(f"⚠️  Row {sheet_row}: Missing data — skipping ({company_name or 'no company'}, {hr_name or 'no name'}, {email or 'no email'})")
            continue

        if email_lower in already_emailed:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            sheet_updates.append({"range": f"D{sheet_row}", "values": [[f"Skipped — duplicate email — {timestamp}"]]})
            print(f"🔁 Row {sheet_row}: Duplicate email ({email}) — skipped")
            skipped_dupes += 1
            continue

        if sent_count >= limit:
            print(f"\n🛑 Reached limit of {limit} emails. Stopping.")
            break

        subject   = get_email_subject(company_name)
        body      = get_email_body(hr_name, company_name)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        print(f"📧 [{sent_count + 1}/{limit}] {'[DRY RUN] Would send' if dry_run else 'Sending'} to {hr_name} ({company_name}) — {email}...", end=" ")

        if dry_run:
            print(f"📋 Subject: {subject}")
            sent_count += 1
            already_emailed.add(email_lower)
            continue

        try:
            send_email(email, subject, body, RESUME_FILE)
            sheet_updates.append({"range": f"D{sheet_row}", "values": [[f"Sent — {timestamp}"]]})
            print("✅ Sent!")
            sent_count += 1
            already_emailed.add(email_lower)
        except smtplib.SMTPAuthenticationError:
            sheet_updates.append({"range": f"D{sheet_row}", "values": [["Failed — Auth failed — check App Password"]]})
            print("❌ Auth failed — check App Password")
            worksheet.batch_update(sheet_updates)
            sys.exit(1)
        except smtplib.SMTPRecipientsRefused:
            sheet_updates.append({"range": f"D{sheet_row}", "values": [[f"Failed — Invalid email address — {timestamp}"]]})
            print("❌ Invalid email address")
            failed_count += 1
        except Exception as e:
            error_msg = str(e)[:80]
            sheet_updates.append({"range": f"D{sheet_row}", "values": [[f"Failed — {error_msg} — {timestamp}"]]})
            print(f"❌ {error_msg}")
            failed_count += 1

        if sent_count < limit:
            delay = random.randint(MIN_DELAY_SECONDS, MAX_DELAY_SECONDS)
            print(f"   ⏳ Waiting {delay}s before next email...")
            time.sleep(delay)

    if sheet_updates and not dry_run:
        worksheet.batch_update(sheet_updates)
        print(f"\n📝 Sheet updated ({len(sheet_updates)} rows written).")

    print("\n" + "=" * 50)
    if dry_run:
        print(f"🔍 DRY RUN complete — {sent_count} emails would have been sent.")
    else:
        print(f"✅ Sent: {sent_count}")
        print(f"❌ Failed: {failed_count}")
        print(f"🔁 Duplicates skipped: {skipped_dupes}")
        print(f"⏭️  Other skipped: {len(all_records) - sent_count - failed_count - skipped_dupes}")
    print("=" * 50)


if __name__ == "__main__":
    main()
