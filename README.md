# Email Automation — Cold Outreach Bot

Automated cold outreach system for job hunting. Reads HR contacts from a Google Sheet, sends personalized emails with resume attached via Gmail SMTP, and writes the send status back to the sheet.

---

## Tracks

| Track | Script | Worksheet |
|---|---|---|
| Product Analyst / PM / APM | `email_automation_product.py` | `Product` |
| Data Engineer / Analyst | `email_automation.py` | `Data Engineer` |

---

## Google Sheet Structure

**Spreadsheet name:** `Cold Outreach Tracker`

| Column | Header | Notes |
|---|---|---|
| A | Company Name | Required |
| B | HR Name | Required |
| C | Email | Required |
| D | Status | Written by the bot |

**Status values:**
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
2. Go to `myaccount.google.com/apppasswords`
3. Create an app password and set it as an environment variable:
```bash
export GMAIL_APP_PASSWORD="your 16-char app password"
```
To make it permanent, add that line to your `~/.zshrc` and run `source ~/.zshrc`.

### 3. Install dependencies
```bash
pip install gspread oauth2client
```

### 4. Place required files in the project folder
- `credentials.json` — GCP service account key
- `aryan_resume_Product.pdf` — resume for product outreach
- `aryan_resume_DE.pdf` — resume for DE outreach

---

## Running the bots

```bash
# Normal run (sends up to MAX_EMAILS_PER_RUN)
python3 email_automation_product.py

# Test with 1 email
python3 email_automation_product.py --limit 1

# Dry run — preview who would be emailed without sending anything
python3 email_automation_product.py --dry-run

# Dry run with a custom limit
python3 email_automation_product.py --dry-run --limit 5

# Data Engineer outreach
python3 email_automation.py
```

---

## Re-run safety
- Rows with `Status` starting with `Sent` are skipped unconditionally
- Duplicate email guard prevents sending twice to the same address within a run

---

## Files not included in this repo
- `credentials.json` — GCP service account key (sensitive)
- `*.pdf` — resume files (personal)

> **Never commit `credentials.json` or your App Password.**
