# Email Automation — Cold Outreach Bot

Automated cold outreach script for job hunting. Reads HR contacts from a Google Sheet, validates emails before sending, sends personalized cold emails with resume attached via Gmail SMTP, and writes send status back to the sheet after every email.

---

## How it works

- Connects to a Google Sheet and reads HR contacts
- Skips rows already marked `Sent` (re-run safe)
- Checks `Email Validity` column before sending — skips unverified, undeliverable, or non-responsive emails
- Skips duplicate emails within the same run
- Sends personalized emails — greeting uses the HR's first name, opening line is randomly picked from 5 variants to avoid spam filter pattern detection
- Writes send status to the sheet immediately after each email (crash-safe)
- Waits a random 30–60s delay between sends

---

## Google Sheet Structure

**Spreadsheet:** `Cold Outreach Tracker` → worksheet: `Product`

| Column | Header | Notes |
|---|---|---|
| A | Company Name | Required |
| B | HR Name | Required |
| C | Email | Required |
| D | Status | Written by the bot |
| E | Email Valid | Written by `validate_emails.py` (DNS check) |
| F | Email Validity | Written by the Google Sheets Email Verification add-on |

**Status values written by the bot (column D):**
- `Sent — YYYY-MM-DD HH:MM:SS`
- `Failed — <reason> — YYYY-MM-DD HH:MM:SS`
- `Skipped — duplicate email — YYYY-MM-DD HH:MM:SS`
- `Skipped — not verified yet — YYYY-MM-DD HH:MM:SS`
- `Skipped — mailbox not deliverable — YYYY-MM-DD HH:MM:SS`
- `Skipped — server did not respond — YYYY-MM-DD HH:MM:SS`

---

## Scripts

### `email_automation_product.py` — the send bot
Reads contacts, validates against `Email Validity` column, sends emails.

### `validate_emails.py` — DNS email validator
Runs syntax + MX record checks on every email in the sheet and writes results to column E. Run this before the Email Verification add-on as a first-pass filter.

---

## Setup

### 1. GCP Service Account
1. Create a GCP project and enable **Sheets API** + **Drive API**
2. Create a Service Account → download the JSON key → rename to `credentials.json`
3. Share your Google Sheet with the service account email as **Editor**

### 2. Gmail App Password
1. Enable 2-Step Verification on your Gmail account
2. Go to `myaccount.google.com/apppasswords` and generate an app password
3. Set it as a permanent environment variable:
```bash
echo 'export GMAIL_APP_PASSWORD="your 16-char app password"' >> ~/.zshrc
source ~/.zshrc
```

### 3. Install dependencies
```bash
pip install gspread oauth2client dnspython
```

### 4. Place required files in the project folder
- `credentials.json` — GCP service account key
- `aryan_resume_Product.pdf` — resume attached to every email

---

## Recommended workflow before each send run

```bash
# Step 1 — DNS validation (catches bad domains, no MX records)
python3 validate_emails.py

# Step 2 — Run the Email Verification add-on in Google Sheets
# (fills column F with Deliverable / Not deliverable / etc.)

# Step 3 — Dry run to preview who will be emailed
python3 email_automation_product.py --dry-run --limit 10

# Step 4 — Send
python3 email_automation_product.py
```

---

## Send bot usage

```bash
# Full run (sends up to 15 emails to verified contacts only)
python3 email_automation_product.py

# Test with 1 email
python3 email_automation_product.py --limit 1

# Dry run — preview only, nothing sent, sheet untouched
python3 email_automation_product.py --dry-run

# Dry run with custom limit
python3 email_automation_product.py --dry-run --limit 5
```

## Validate emails usage

```bash
# Test on first 5 rows
python3 validate_emails.py --limit 5

# Full sheet
python3 validate_emails.py
```

---

## Files not included in this repo
- `credentials.json` — GCP service account key (sensitive)
- `*.pdf` — resume (personal)

> Never commit `credentials.json` or your App Password.
