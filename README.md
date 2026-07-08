# Email Automation — Cold Outreach Bot

Automated cold outreach script for job hunting. Reads HR contacts from a Google Sheet, sends personalized cold emails with resume attached via Gmail SMTP, and writes send status back to the sheet.

---

## How it works

- Connects to a Google Sheet and reads HR contacts
- Skips rows already marked `Sent` (re-run safe)
- Skips duplicate emails within the same run
- Sends personalized emails — greeting uses the HR's first name, opening line is randomly picked from 5 variants to avoid spam filter pattern detection
- Writes send status back to the sheet in a single batch update at the end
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

**Status values written by the bot:**
- `Sent — YYYY-MM-DD HH:MM:SS`
- `Failed — <reason> — YYYY-MM-DD HH:MM:SS`
- `Skipped — duplicate email — YYYY-MM-DD HH:MM:SS`

---

## Setup

### 1. GCP Service Account
1. Create a GCP project and enable **Sheets API** + **Drive API**
2. Create a Service Account → download the JSON key → rename to `credentials.json`
3. Share your Google Sheet with the service account email as **Editor**

### 2. Gmail App Password
1. Enable 2-Step Verification on your Gmail account
2. Go to `myaccount.google.com/apppasswords` and generate an app password
3. Set it as an environment variable:
```bash
export GMAIL_APP_PASSWORD="your 16-char app password"
```
To make it permanent, add that line to `~/.zshrc` and run `source ~/.zshrc`.

### 3. Install dependencies
```bash
pip install gspread oauth2client
```

### 4. Place required files in the project folder
- `credentials.json` — GCP service account key
- `aryan_resume_Product.pdf` — resume attached to every email

---

## Usage

```bash
# Preview who would be emailed — no emails sent, sheet untouched
python3 email_automation_product.py --dry-run

# Dry run with a custom limit
python3 email_automation_product.py --dry-run --limit 5

# Test with 1 real email
python3 email_automation_product.py --limit 1

# Full run (sends up to 15 emails)
python3 email_automation_product.py
```

---

## Files not included in this repo
- `credentials.json` — GCP service account key (sensitive)
- `*.pdf` — resume (personal)

> Never commit `credentials.json` or your App Password.
