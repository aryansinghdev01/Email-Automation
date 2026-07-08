"""
Bounce Checker
Author: Aryan Singh
-------------------------------
Scans your Gmail inbox for bounce-back (NDR) emails from Google's
mailer-daemon, extracts the failed email addresses, and updates
the matching rows in your Google Sheet to "Bounced - NDR".

Run this after each email campaign:
    python3 bounce_checker.py

How it works:
  1. Logs into Gmail via IMAP using your App Password
  2. Searches for unread bounce emails (from mailer-daemon)
  3. Extracts the failed recipient email from each bounce
  4. Finds that email in either Google Sheet worksheet
  5. Updates the Status column → "Bounced - NDR — <timestamp>"
  6. Marks the bounce email as read so it's not processed again
"""

import imaplib
import email
from email.header import decode_header
import re
import sys
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime

# ============================================================
# CONFIGURATION
# ============================================================

SENDER_EMAIL     = "devsingh13102002@gmail.com"
APP_PASSWORD     = "lsmk ngxj wjwx uoyf"

CREDENTIALS_FILE = "credentials.json"
SPREADSHEET_NAME = "Cold Outreach Tracker"
WORKSHEETS       = ["Data Engineer", "Product"]   # both checked every run

# ============================================================
# GMAIL IMAP
# ============================================================

def connect_gmail():
    mail = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    mail.login(SENDER_EMAIL, APP_PASSWORD)
    mail.select("INBOX")
    return mail


def fetch_bounce_emails(mail, all_mode: bool = False):
    """Return list of (uid, message) for NDR emails.
    all_mode=True  → scans all bounce emails including already-read (backfill)
    all_mode=False → only unread bounces (default, for ongoing use)
    Only returns permanent failures — Delay notifications are skipped.
    """
    if all_mode:
        criteria = '(FROM "mailer-daemon@googlemail.com" SUBJECT "Failure")'
    else:
        criteria = '(UNSEEN FROM "mailer-daemon@googlemail.com" SUBJECT "Failure")'

    _, uids = mail.uid("search", None, criteria)

    uid_list = uids[0].split()
    if not uid_list:
        return []

    bounces = []
    for uid in uid_list:
        _, data = mail.uid("fetch", uid, "(RFC822)")
        raw = data[0][1]
        msg = email.message_from_bytes(raw)
        bounces.append((uid, msg))

    return bounces


def extract_failed_email(msg) -> str | None:
    """
    Extract the failed recipient address from an NDR email.
    Tries three strategies in order:
      1. delivery-status MIME part (most reliable)
      2. Regex scan for 'Final-Recipient' / 'Original-Recipient' headers
      3. Regex scan of plain-text body as fallback
    """
    body_text = ""

    for part in msg.walk():
        content_type = part.get_content_type()

        # Strategy 1 — delivery-status MIME part
        if content_type == "message/delivery-status":
            payload = part.get_payload(decode=True)
            if payload:
                status_text = payload.decode("utf-8", errors="ignore")
            else:
                # Sometimes it's a list of sub-parts
                status_text = str(part.get_payload())

            match = re.search(
                r"(?:Final|Original)-Recipient:\s*rfc822;\s*([\w.+%-]+@[\w.-]+\.\w+)",
                status_text, re.IGNORECASE
            )
            if match:
                return match.group(1).strip().lower()

        # Collect plain text for fallback
        if content_type == "text/plain":
            payload = part.get_payload(decode=True)
            if payload:
                body_text += payload.decode("utf-8", errors="ignore")

    # Strategy 2 — Google NDR-specific patterns in plain-text body
    patterns = [
        # "Your message to foo@bar.com has been blocked"
        r"Your message to\s+([\w.+%-]+@[\w.-]+\.\w+)",
        # "delivering your message to foo@bar.com"
        r"delivering your message to\s+([\w.+%-]+@[\w.-]+\.\w+)",
        # "problem delivering your message to foo@bar.com"
        r"problem delivering your message to\s+([\w.+%-]+@[\w.-]+\.\w+)",
        # "message to foo@bar.com" generic fallback
        r"message to\s+([\w.+%-]+@[\w.-]+\.\w+)",
        # Generic fallbacks
        r"The email account that you tried to reach.*?([\w.+%-]+@[\w.-]+\.\w+)",
        r"does not exist.*?([\w.+%-]+@[\w.-]+\.\w+)",
        r"(?:address|recipient|failed|undeliverable)[^\n]*?([\w.+%-]+@[\w.-]+\.\w+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, body_text, re.IGNORECASE | re.DOTALL)
        if match:
            addr = match.group(1).strip().lower()
            if addr != SENDER_EMAIL.lower():
                return addr

    # Strategy 3 — scan the subject line
    subject = msg.get("Subject", "")
    match = re.search(r"([\w.+%-]+@[\w.-]+\.\w+)", subject)
    if match:
        addr = match.group(1).strip().lower()
        # Exclude the sender's own address
        if addr != SENDER_EMAIL.lower():
            return addr

    return None


def mark_as_read(mail, uid):
    mail.uid("store", uid, "+FLAGS", "\\Seen")


# ============================================================
# GOOGLE SHEETS
# ============================================================

def connect_spreadsheet():
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    creds  = ServiceAccountCredentials.from_json_keyfile_name(CREDENTIALS_FILE, scope)
    client = gspread.authorize(creds)
    return client.open(SPREADSHEET_NAME)


def build_email_index(spreadsheet) -> dict:
    """
    Returns { email_lower: (worksheet, row_number) }
    for every row in all watched worksheets.
    """
    index = {}
    for ws_name in WORKSHEETS:
        try:
            ws = spreadsheet.worksheet(ws_name)
        except gspread.exceptions.WorksheetNotFound:
            print(f"⚠️  Worksheet '{ws_name}' not found — skipping.")
            continue

        all_rows = ws.get_all_values()
        for i, row in enumerate(all_rows[1:], start=2):   # row 1 = header
            if len(row) >= 3:
                email = row[2].strip().lower()
                if email:
                    index[email] = (ws, i)
    return index


def _get_text_snippet(msg) -> str:
    """Return a short plain-text snippet from a message for debugging."""
    for part in msg.walk():
        if part.get_content_type() == "text/plain":
            payload = part.get_payload(decode=True)
            if payload:
                return payload.decode("utf-8", errors="ignore").strip()
    return "(no plain text part)"


def mark_bounced(ws, row_num: int, failed_email: str):
    timestamp  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ws.update_cell(row_num, 4, f"Bounced - NDR — {timestamp}")
    print(f"   ↳ Marked row {row_num} as bounced: {failed_email}")


# ============================================================
# MAIN
# ============================================================

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Bounce Checker")
    parser.add_argument(
        "--all", action="store_true",
        help="Scan ALL bounce emails (including already-read) for backfilling past rows"
    )
    args = parser.parse_args()
    all_mode = args.all

    mode_label = "ALL historical" if all_mode else "unread"
    print(f"\n{'='*50}")
    print(f"  Bounce Checker")
    print(f"  Mode: scanning {mode_label} NDR emails...")
    print(f"{'='*50}\n")

    # Connect Gmail
    print("📬 Connecting to Gmail via IMAP...")
    try:
        mail = connect_gmail()
    except imaplib.IMAP4.error as e:
        print(f"❌ Gmail login failed: {e}")
        print("   Check your App Password in the script config.")
        sys.exit(1)

    bounces = fetch_bounce_emails(mail, all_mode=all_mode)

    if not bounces:
        print(f"✅ No {mode_label} bounce emails found. All clear!")
        mail.logout()
        return

    print(f"📨 Found {len(bounces)} unread bounce email(s).\n")

    # Connect Google Sheets
    print("📊 Loading Google Sheet contact index...")
    try:
        spreadsheet = connect_spreadsheet()
        email_index = build_email_index(spreadsheet)
    except Exception as e:
        print(f"❌ Google Sheets error: {e}")
        mail.logout()
        sys.exit(1)

    print(f"   {len(email_index)} contacts indexed across {len(WORKSHEETS)} worksheets.\n")

    matched   = 0
    unmatched = 0

    for uid, msg in bounces:
        subject = msg.get("Subject", "(no subject)")
        print(f"🔍 Processing: {subject[:60]}")

        failed_email = extract_failed_email(msg)

        if not failed_email:
            # Print raw body snippet to help debug extraction failures
            raw_snippet = _get_text_snippet(msg)
            print(f"   ↳ Could not extract failed email.")
            print(f"   ↳ Body snippet: {raw_snippet[:200]}")
            unmatched += 1
            mark_as_read(mail, uid)
            continue

        print(f"   ↳ Extracted: {failed_email}")

        if failed_email in email_index:
            ws, row_num = email_index[failed_email]
            mark_bounced(ws, row_num, failed_email)
            matched += 1
        else:
            print(f"   ↳ Not in sheet. Sheet emails sample: {list(email_index.keys())[:3]}")
            unmatched += 1

        mark_as_read(mail, uid)

    mail.logout()

    print(f"\n{'='*50}")
    print(f"✅ Bounces matched & updated in sheet: {matched}")
    print(f"⚠️  Bounces not matched (not in sheet):  {unmatched}")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    main()
