"""
HR Prospect Finder — Powered by Google Gemini API
Author: Aryan Singh
-------------------------------
Uses Gemini AI to generate HR contact lists for target companies,
saves to CSV (deduped), ready to be appended to Google Sheets.

Usage:
    python3 prospect_finder.py --domain data       # Data Engineer / Analyst roles
    python3 prospect_finder.py --domain product    # Product Analyst / PM / APM roles

    Optional flags:
    --count 30        how many contacts to request (default: 20)
    --city Bangalore  target city hint (default: Gurugram)

Output:
    data_prospects.csv     (appended each run, deduped by email)
    product_prospects.csv  (appended each run, deduped by email)

Note:
    LLM-generated emails may not always be valid. Treat this CSV as
    a starting list — verify high-priority contacts before sending.
"""

from google import genai
import json
import csv
import os
import argparse
import re
import sys
from datetime import datetime

# ============================================================
# CONFIGURATION
# ============================================================

GEMINI_API_KEY = "AIzaSyBUCxmpgKN8cT-cVn9J013HnXGO2KMkzQM"

DOMAIN_CONFIG = {
    "data": {
        "output_file": "data_prospects.csv",
        "roles": "Data Engineer, Data Analyst, Analytics Engineer, BI Engineer",
        "industry_hint": "D2C, e-commerce, fintech, SaaS, or data-driven product companies",
    },
    "product": {
        "output_file": "product_prospects.csv",
        "roles": "Product Analyst, Product Manager, Associate Product Manager (APM), Growth PM",
        "industry_hint": "D2C, e-commerce, fintech, edtech, healthtech, or consumer tech companies",
    },
}

CSV_HEADERS = ["Company Name", "HR Name", "Email", "Status"]

# ============================================================
# PROMPT BUILDER
# ============================================================

def build_prompt(domain: str, city: str, count: int) -> str:
    cfg = DOMAIN_CONFIG[domain]
    return f"""You are a recruitment data assistant. Generate a list of {count} HR contacts
at companies in {city}, India that are actively hiring for {cfg['roles']} roles.

Target companies: {cfg['industry_hint']}, ideally with 50–5000 employees.

For each contact, provide:
- company_name: the company's name
- hr_name: full name of the HR/Talent Acquisition person
- email: their professional email address (use standard formats like
  firstname@company.com, firstname.lastname@company.com, etc.)
- job_title: their job title (e.g. HR Manager, Talent Acquisition Lead, Recruiter)

Return ONLY a valid JSON array. No explanation, no markdown, no code fences.
Example format:
[
  {{
    "company_name": "Example Corp",
    "hr_name": "Priya Sharma",
    "email": "priya.sharma@examplecorp.com",
    "job_title": "HR Manager"
  }}
]

Generate {count} unique contacts now:"""


# ============================================================
# GEMINI CALL
# ============================================================

def fetch_prospects(domain: str, city: str, count: int) -> list[dict]:
    client = genai.Client(api_key=GEMINI_API_KEY)

    prompt = build_prompt(domain, city, count)
    print(f"🤖 Asking Gemini for {count} {domain} HR contacts in {city}...")

    try:
        # Try flash 2.0 first, fall back to 1.5 flash if quota exceeded
        for model_id in ["gemini-3-flash-preview", "gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.0-flash-lite"]:
            try:
                response = client.models.generate_content(
                    model=model_id,
                    contents=prompt,
                )
                print(f"   (model: {model_id})")
                raw = response.text.strip()
                break
            except Exception as model_err:
                if "RESOURCE_EXHAUSTED" in str(model_err) or "429" in str(model_err):
                    print(f"   ⚠️  {model_id} quota hit, trying next model...")
                    continue
                raise model_err
        else:
            raise Exception("All models hit quota limits. Wait a few minutes and retry.")
    except Exception as e:
        print(f"❌ Gemini API error: {e}")
        sys.exit(1)

    # Strip markdown code fences if Gemini wraps in ```json ... ```
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    try:
        contacts = json.loads(raw)
        if not isinstance(contacts, list):
            raise ValueError("Response is not a JSON array")
    except (json.JSONDecodeError, ValueError) as e:
        print(f"❌ Failed to parse Gemini response as JSON: {e}")
        print(f"   Raw response preview: {raw[:300]}")
        sys.exit(1)

    print(f"✅ Gemini returned {len(contacts)} contacts.")
    return contacts


# ============================================================
# CSV HELPERS
# ============================================================

def load_existing_emails(filepath: str) -> set:
    """Return a set of lowercase emails already in the CSV."""
    if not os.path.exists(filepath):
        return set()
    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return {row["Email"].strip().lower() for row in reader if row.get("Email")}


def append_to_csv(filepath: str, contacts: list[dict], existing_emails: set) -> tuple[int, int]:
    """Append new contacts to CSV. Returns (added, skipped)."""
    file_exists = os.path.exists(filepath)
    added = 0
    skipped = 0

    with open(filepath, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        if not file_exists:
            writer.writeheader()

        for c in contacts:
            email = str(c.get("email", "")).strip()
            company = str(c.get("company_name", "")).strip()
            hr_name = str(c.get("hr_name", "")).strip()

            if not email or not company or not hr_name:
                skipped += 1
                continue

            if email.lower() in existing_emails:
                skipped += 1
                continue

            writer.writerow({
                "Company Name": company,
                "HR Name": hr_name,
                "Email": email,
                "Status": "",
            })
            existing_emails.add(email.lower())
            added += 1

    return added, skipped


# ============================================================
# MAIN
# ============================================================

def main():
    parser = argparse.ArgumentParser(description="HR Prospect Finder — Gemini powered")
    parser.add_argument(
        "--domain",
        required=True,
        choices=["data", "product"],
        help="Target role domain: 'data' or 'product'",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=20,
        help="Number of contacts to request (default: 20)",
    )
    parser.add_argument(
        "--city",
        type=str,
        default="Gurugram",
        help="Target city hint (default: Gurugram)",
    )
    args = parser.parse_args()

    output_file = DOMAIN_CONFIG[args.domain]["output_file"]

    print(f"\n{'='*50}")
    print(f"  HR Prospect Finder — {args.domain.upper()} roles")
    print(f"  City: {args.city}  |  Requesting: {args.count} contacts")
    print(f"  Output: {output_file}")
    print(f"{'='*50}\n")

    # Load already-saved emails to avoid duplicates
    existing_emails = load_existing_emails(output_file)
    print(f"🔒 {len(existing_emails)} emails already in {output_file} (will skip duplicates).\n")

    # Fetch from Gemini
    contacts = fetch_prospects(args.domain, args.city, args.count)

    # Write to CSV
    added, skipped = append_to_csv(output_file, contacts, existing_emails)

    print(f"\n{'='*50}")
    print(f"✅ Added:   {added} new contacts → {output_file}")
    print(f"🔁 Skipped: {skipped} (duplicates or missing fields)")
    print(f"{'='*50}")
    print(f"\n⚠️  Reminder: LLM-generated emails may not always be valid.")
    print(f"   Review the CSV before appending to Google Sheets.\n")


if __name__ == "__main__":
    main()
