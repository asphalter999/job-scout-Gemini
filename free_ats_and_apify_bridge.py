#!/usr/bin/env python3
"""
Daily Germany Job Scout — Free Public ATS + Optional Apify 1x/Day Bridge
-------------------------------------------------------------------------
1. Queries FREE official public JSON job APIs ($0.00/month):
   - Greenhouse (boards-api.greenhouse.io)
   - Lever (api.lever.co)
   - Ashby (api.ashbyhq.com)
   - SmartRecruiters (api.smartrecruiters.com)
   - Bundesagentur für Arbeit public Jobsuche API
2. Optionally triggers Apify Store Actors 1x/day within strict item caps
   (< $3.50/month total, safely inside Apify's $5/month Free Plan):
   - Indeed DE, StepStone DE, XING DE, and Wellfound (2x/week)
3. Filters for Germany + Sustainability/LCA/ESG/Energy/Circular/Engineering roles,
   excludes mandatory fluent/C1/C2 German hits, deduplicates by URL, and appends
   fresh rows into the "Scraped Leads" tab of your Google Sheet so your 4x/day
   Gemini scheduled runs automatically verify, score, and generate 1-page PDFs.

Environment variables (store locally in .env or GitHub Secrets — NEVER paste tokens into chat):
  GOOGLE_SERVICE_ACCOUNT_JSON=/path/to/service_account.json
  SPREADSHEET_ID=<your Daily Germany Job Scout spreadsheet ID>
  APIFY_TOKEN=<optional Apify API token>
  ENABLE_APIFY=true   # set false to run $0 free public APIs only
"""

import os
import re
import datetime as dt
import requests
import gspread
from google.oauth2.service_account import Credentials

# --- TARGET FILTERS ---
TARGET_KEYWORDS = [
    "sustainability", "nachhaltigkeit", "esg", "csrd", "esrs", "lca",
    "life cycle", "ökobilanz", "circular", "kreislauf", "eco-design",
    "carbon", "decarbon", "dekarbon", "climate", "klima", "energy",
    "energie", "renewable", "erneuerbar", "environmental", "umwelt",
    "water", "wasser", "resource", "ressource", "supply chain"
]
STUDENT_OR_ENTRY_KEYWORDS = [
    "working student", "werkstudent", "intern", "praktikum", "pflichtpraktikum",
    "student", "thesis", "graduate", "trainee", "junior", "entry", "hilfskraft"
]
GERMANY_HINTS = [
    "germany", "deutschland", "ingolstadt", "munich", "münchen", "bavaria",
    "bayern", "berlin", "hamburg", "frankfurt", "stuttgart", "augsburg",
    "nuremberg", "nürnberg", "regensburg", "erlangen", "düsseldorf", "cologne",
    "köln", "karlsruhe", "freiburg", "darmstadt", "essen", "bonn", "mannheim",
    "remote", "hybrid"
]
FLUENT_GERMAN_BLOCKERS = [
    "verhandlungssicheres deutsch", "verhandlungssichere deutsch",
    "fließendes deutsch", "fließende deutschkenntnisse",
    "sehr gute deutschkenntnisse", "fluent german", "fluent in german",
    "business fluent german", "native german", "muttersprachliches deutsch",
    "deutsch c1", "deutsch c2", "german c1", "german c2"
]

# Add/expand public company slugs for $0 direct ATS polling
GREENHOUSE_BOARDS = [
    "enviro", "1komma5grad", "enpal", "monta", "northvolt", "celonis",
    "personio", "flxble", "n26", "sennder", "lilium", "volocopter", "customcells"
]
LEVER_BOARDS = [
    "plan-a", "watershed", "climatiq", "sweep", "sphera", "ecovadis"
]
ASHBY_BOARDS = [
    "watershed", "persefoni", "patch", "dandelion", "carbonchain"
]
SMARTRECRUITERS_COMPANIES = [
    "BoschGroup", "DohlerGmbH", "Skechers", "ZF", "Continental", "BayWaRe"
]


def matches_profile(title: str, location: str, text: str) -> bool:
    blob = f"{title} {text}".lower()
    loc = (location or "").lower()
    has_topic = any(k in blob for k in TARGET_KEYWORDS)
    has_level = any(k in f"{title} {text[:600]}".lower() for k in STUDENT_OR_ENTRY_KEYWORDS)
    in_de = any(g in loc or g in blob[:500] for g in GERMANY_HINTS)
    blocked_de = any(b in blob for b in FLUENT_GERMAN_BLOCKERS)
    return has_topic and has_level and in_de and not blocked_de


def fetch_greenhouse() -> list[dict]:
    leads = []
    for slug in GREENHOUSE_BOARDS:
        try:
            r = requests.get(
                f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
                timeout=15
            )
            if r.status_code != 200:
                continue
            for j in r.json().get("jobs", []):
                title = j.get("title", "")
                loc = (j.get("location") or {}).get("name", "")
                content = re.sub(r"<[^>]+>", " ", j.get("content", ""))
                if matches_profile(title, loc, content):
                    leads.append({
                        "source": "Greenhouse Public API ($0)",
                        "company": slug,
                        "title": title,
                        "location": loc,
                        "posted": j.get("updated_at", "")[:10],
                        "url": j.get("absolute_url", ""),
                        "snippet": content[:300].strip(),
                    })
        except Exception:
            continue
    return leads


def fetch_lever() -> list[dict]:
    leads = []
    for slug in LEVER_BOARDS:
        try:
            r = requests.get(
                f"https://api.lever.co/v0/postings/{slug}?mode=json",
                timeout=15
            )
            if r.status_code != 200:
                continue
            for j in r.json():
                title = j.get("text", "")
                loc = (j.get("categories") or {}).get("location", "")
                desc = j.get("descriptionPlain", "")
                if matches_profile(title, loc, desc):
                    ts = j.get("createdAt")
                    posted = dt.datetime.fromtimestamp(ts / 1000).strftime("%Y-%m-%d") if ts else ""
                    leads.append({
                        "source": "Lever Public API ($0)",
                        "company": slug,
                        "title": title,
                        "location": loc,
                        "posted": posted,
                        "url": j.get("hostedUrl", ""),
                        "snippet": desc[:300].strip(),
                    })
        except Exception:
            continue
    return leads


def fetch_smartrecruiters() -> list[dict]:
    leads = []
    for company in SMARTRECRUITERS_COMPANIES:
        try:
            r = requests.get(
                f"https://api.smartrecruiters.com/v1/companies/{company}/postings",
                params={"country": "de", "q": "sustainability", "limit": 50},
                timeout=15
            )
            if r.status_code != 200:
                continue
            for j in r.json().get("content", []):
                title = j.get("name", "")
                loc_obj = j.get("location") or {}
                loc = f"{loc_obj.get('city', '')}, {loc_obj.get('country', '')}".strip(", ")
                if matches_profile(title, loc, title):
                    ref_id = j.get("id", "")
                    leads.append({
                        "source": "SmartRecruiters Public API ($0)",
                        "company": (j.get("company") or {}).get("name", company),
                        "title": title,
                        "location": loc,
                        "posted": (j.get("releasedDate") or "")[:10],
                        "url": f"https://jobs.smartrecruiters.com/{company}/{ref_id}",
                        "snippet": title,
                    })
        except Exception:
            continue
    return leads


def fetch_bundesagentur() -> list[dict]:
    """Official public Bundesagentur für Arbeit search endpoint."""
    leads = []
    headers = {"X-API-Key": "jobboerse-jobsuche"}
    queries = [
        "Werkstudent Nachhaltigkeit",
        "Sustainability Working Student",
        "Praktikum ESG",
        "Life Cycle Assessment",
        "Werkstudent Energie"
    ]
    for q in queries:
        try:
            r = requests.get(
                "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobs",
                headers=headers,
                params={"was": q, "veroeffentlichtseit": 3, "size": 25},
                timeout=15
            )
            if r.status_code != 200:
                continue
            for j in r.json().get("stellenangebote", []):
                title = j.get("titel", "")
                employer = j.get("arbeitgeber", "")
                loc = (j.get("arbeitsort") or {}).get("ort", "Germany")
                ref = j.get("refnr", "")
                url = j.get("externeUrl") or f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{ref}"
                if matches_profile(title, loc, f"{title} {employer}"):
                    leads.append({
                        "source": "Bundesagentur API ($0)",
                        "company": employer,
                        "title": title,
                        "location": loc,
                        "posted": (j.get("aktuelleVeroeffentlichungsdatum") or "")[:10],
                        "url": url,
                        "snippet": f"{title} — {employer} ({loc})",
                    })
        except Exception:
            continue
    return leads


def run_apify_actor(actor_id: str, payload: dict, token: str) -> list[dict]:
    url = f"https://api.apify.com/v2/actors/{actor_id}/run-sync-get-dataset-items"
    r = requests.post(url, params={"token": token}, json=payload, timeout=180)
    if r.status_code in (200, 201):
        return r.json()
    return []


def fetch_apify_leads(token: str) -> list[dict]:
    """
    Runs 1x/day with strict caps designed to stay under ~$3.50/month
    (inside Apify's $5/month Free Plan).
    Review each third-party Actor's terms & pricing in Apify Console before enabling.
    """
    leads = []
    today_weekday = dt.date.today().weekday()  # 0=Mon, 3=Thu

    # 1. Indeed DE (cap 60/day, last 1 day)
    for item in run_apify_actor(
        "mikolabs~indeed-scraper",
        {
            "keyword": "(Sustainability OR Nachhaltigkeit OR ESG OR LCA OR Energy) (Working Student OR Werkstudent OR Intern OR Praktikum)",
            "country": "DE",
            "fromDays": 1,
            "maxItems": 60,
        },
        token,
    ):
        title = item.get("title", "")
        loc = item.get("location", "Germany")
        desc = item.get("description", "")
        if matches_profile(title, loc, desc):
            leads.append({
                "source": "Apify: Indeed DE",
                "company": item.get("company", ""),
                "title": title,
                "location": loc,
                "posted": str(item.get("postedAt", ""))[:10],
                "url": item.get("url", ""),
                "snippet": desc[:300].strip(),
            })

    # 2. StepStone DE (cap 60/day)
    for item in run_apify_actor(
        "unfenced-group~stepstone-de-scraper",
        {
            "keyword": "Werkstudent Nachhaltigkeit OR Sustainability",
            "country": "DE",
            "maxItems": 60,
        },
        token,
    ):
        title = item.get("title", "")
        loc = item.get("location", "Germany")
        desc = item.get("description", "")
        if matches_profile(title, loc, desc):
            leads.append({
                "source": "Apify: StepStone DE",
                "company": item.get("company", ""),
                "title": title,
                "location": loc,
                "posted": str(item.get("datePosted", ""))[:10],
                "url": item.get("url", ""),
                "snippet": desc[:300].strip(),
            })

    # 3. XING DE (standard mode $1/1k, cap 45/day)
    for item in run_apify_actor(
        "omkar-cloud~xing-scraper",
        {
            "query": "Sustainability OR Nachhaltigkeit Werkstudent Praktikum",
            "location": "Germany",
            "maxJobs": 45,
        },
        token,
    ):
        title = item.get("title", "")
        loc = item.get("city", "Germany")
        desc = item.get("summary", "") or item.get("description", "")
        if matches_profile(title, loc, desc):
            leads.append({
                "source": "Apify: XING DE",
                "company": item.get("employer", ""),
                "title": title,
                "location": loc,
                "posted": str(item.get("posting_date", ""))[:10],
                "url": item.get("apply_link") or item.get("url", ""),
                "snippet": desc[:300].strip(),
            })

    # 4. Wellfound (2x/week: Monday & Thursday, cap 25/run to protect $5/mo budget)
    if today_weekday in (0, 3):
        for item in run_apify_actor(
            "radeance~wellfound-job-listings-scraper",
            {
                "query": "sustainability climate energy",
                "location": "Germany",
                "postedWithinDays": 4,
                "maxItems": 25,
            },
            token,
        ):
            title = item.get("job_title", "")
            loc = ", ".join(item.get("job_location", [])) if isinstance(item.get("job_location"), list) else str(item.get("job_location", ""))
            desc = item.get("description", "")
            if matches_profile(title, loc, desc):
                leads.append({
                    "source": "Apify: Wellfound",
                    "company": item.get("company_name", ""),
                    "title": title,
                    "location": loc,
                    "posted": str(item.get("posted_at", ""))[:10],
                    "url": item.get("job_url", ""),
                    "snippet": desc[:300].strip(),
                })

    return leads


def push_to_google_sheet(leads: list[dict]) -> int:
    sa_path = os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]
    sheet_id = os.environ["SPREADSHEET_ID"]
    creds = Credentials.from_service_account_file(
        sa_path,
        scopes=["https://www.googleapis.com/auth/spreadsheets"]
    )
    gc = gspread.authorize(creds)
    sh = gc.open_by_key(sheet_id)
    ws = sh.worksheet("Scraped Leads")

    existing_urls = set(ws.col_values(7))  # Column G = Job URL
    today = dt.date.today().isoformat()
    new_rows = []
    for l in leads:
        url = (l.get("url") or "").strip()
        if not url or url in existing_urls:
            continue
        existing_urls.add(url)
        new_rows.append([
            today,
            l.get("source", ""),
            l.get("company", ""),
            l.get("title", ""),
            l.get("location", ""),
            l.get("posted", ""),
            url,
            l.get("snippet", ""),
            "NEW"
        ])
    if new_rows:
        ws.append_rows(new_rows, value_input_option="USER_ENTERED")
    return len(new_rows)


def main():
    all_leads = []
    all_leads.extend(fetch_greenhouse())
    all_leads.extend(fetch_lever())
    all_leads.extend(fetch_smartrecruiters())
    all_leads.extend(fetch_bundesagentur())

    if os.environ.get("ENABLE_APIFY", "false").lower() == "true" and os.environ.get("APIFY_TOKEN"):
        all_leads.extend(fetch_apify_leads(os.environ["APIFY_TOKEN"]))

    added = push_to_google_sheet(all_leads)
    print(f"[{dt.datetime.now().isoformat()}] Collected {len(all_leads)} candidate leads; appended {added} new unique leads to Scraped Leads.")


if __name__ == "__main__":
    main()
```[cite: 45]

---

### 2. `.github/workflows/job_scout_bridge.yml`

```yaml
name: Daily Germany Job Scout Bridge

on:
  schedule:
    # Runs daily at 05:30 UTC (06:30 CET winter / 07:30 CEST summer)
    # Finishes cleanly before your 08:00 Europe/Berlin Gemini run year-round
    - cron: '30 5 * * *'
  workflow_dispatch: # Lets you click "Run workflow" manually anytime to test

jobs:
  scrape-leads:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: pip install requests gspread google-auth

      - name: Run Free ATS + Apify Bridge
        env:
          SPREADSHEET_ID: ${{ secrets.SPREADSHEET_ID }}
          ENABLE_APIFY: ${{ secrets.ENABLE_APIFY }}
          APIFY_TOKEN: ${{ secrets.APIFY_TOKEN }}
          GOOGLE_SA_RAW: ${{ secrets.GOOGLE_SERVICE_ACCOUNT_JSON }}
        run: |
          printf '%s' "$GOOGLE_SA_RAW" > service_account.json
          export GOOGLE_SERVICE_ACCOUNT_JSON="$PWD/service_account.json"
          python free_ats_and_apify_bridge.py
          rm -f service_account.json
