#!/usr/bin/env python3
"""
Daily Germany Job Scout — Direct Company & Startup Career Feeds ($0) + Rotated Apify Bridge
-------------------------------------------------------------------------------------------
1. DIRECT COMPANY & STARTUP CAREER WEBSITES ($0.00/month — runs DAILY, NO Apify used):
   - Infineon Technologies (jobs.infineon.com Eightfold API)
   - Personio Public XML Feeds (*.jobs.personio.de / .com) — 40+ German climate/ESG startups
   - Recruitee Public JSON Feeds (*.recruitee.com/api/offers/) — European/German startups
   - Greenhouse Public API (boards-api.greenhouse.io)
   - Lever Public API (api.lever.co)
   - Ashby Public API (api.ashbyhq.com)
   - SmartRecruiters Public API (api.smartrecruiters.com)
   - Bundesagentur für Arbeit Public Jobsuche API

2. JOB-LISTING WEBSITES ONLY VIA APIFY (Day-of-week rotation to stay inside $5/mo Free Plan):
   - Mon / Wed / Fri: LinkedIn DE (30) + StepStone DE (35)
   - Tue / Thu / Sat: Indeed DE (25) + XING DE (30)
   - Sun:             LinkedIn DE (30) + Wellfound Startups DE (25)

3. ROLE SCOPE:
   - Accepts Full-Time (Vollzeit), Working Student (Werkstudent), Internship (Praktikum /
     Pflichtpraktikum), Thesis, and Graduate/Junior sustainability & engineering roles.
   - Excludes Senior/Lead/Director/VP roles and mandatory C1/C2/fluent German postings.
   - Deduplicates by URL and appends fresh leads to the "Scraped Leads" tab (status: NEW).
"""

import os
import re
import datetime as dt
import xml.etree.ElementTree as ET
import requests
import gspread
from google.oauth2.service_account import Credentials

# --- TARGET FILTERS ---
TARGET_KEYWORDS = [
    "sustainability", "nachhaltigkeit", "esg", "csrd", "esrs", "lca",
    "life cycle", "ökobilanz", "circular", "kreislauf", "eco-design",
    "carbon", "decarbon", "dekarbon", "climate", "klima", "energy",
    "energie", "renewable", "erneuerbar", "environmental", "umwelt",
    "water", "wasser", "resource", "ressource", "supply chain",
    "photovoltaik", "solar", "wind", "battery", "batterie", "hydrogen",
    "wasserstoff", "ehs", "hse", "iso 14001", "iso 50001", "fusion",
    "cleantech", "greentech", "net zero", "emissions", "scope 3"
]

ROLE_LEVEL_KEYWORDS = [
    # Student / Intern / Entry
    "working student", "werkstudent", "intern", "praktikum", "pflichtpraktikum",
    "student", "thesis", "graduate", "trainee", "junior", "entry", "hilfskraft",
    # Full-time / Regular roles
    "full-time", "full time", "vollzeit", "engineer", "ingenieur", "specialist",
    "spezialist", "analyst", "consultant", "berater", "referent", "coordinator",
    "koordinator", "manager", "scientist", "associate", "projektmanager",
    "project manager", "expert", "experte", "operations"
]

SENIORITY_BLOCKERS = [
    "senior ", "sr. ", "sr ", "lead ", "principal ", "staff ", "head of",
    "director", "vice president", "vp ", "chief ", "abteilungsleiter",
    "bereichsleiter", "geschäftsführer", "teamleiter", "team lead",
    "7+ years", "8+ years", "10+ years", "mindestens 5 jahre", "mindestens 7 jahre"
]

GERMANY_HINTS = [
    "germany", "deutschland", "ingolstadt", "munich", "münchen", "bavaria",
    "bayern", "berlin", "hamburg", "frankfurt", "stuttgart", "augsburg",
    "nuremberg", "nürnberg", "regensburg", "erlangen", "düsseldorf", "cologne",
    "köln", "karlsruhe", "freiburg", "darmstadt", "essen", "bonn", "mannheim",
    "aachen", "ulm", "würzburg", "leipzig", "dresden", "hannover", "bremen",
    "remote", "hybrid"
]

FLUENT_GERMAN_BLOCKERS = [
    "verhandlungssicheres deutsch", "verhandlungssichere deutsch",
    "fließendes deutsch", "fließende deutschkenntnisse",
    "sehr gute deutschkenntnisse", "fluent german", "fluent in german",
    "business fluent german", "native german", "muttersprachliches deutsch",
    "deutsch c1", "deutsch c2", "german c1", "german c2"
]

# --- $0 DIRECT PUBLIC ATS BOARDS (MAJOR COMPANIES + GERMAN CLIMATE/ESG STARTUPS) ---
PERSONIO_STARTUPS = [
    "carbmee", "reonic", "suena", "gropyus", "autarc", "metergrid",
    "metiundo", "osapiens", "integritynext", "traceless", "thermosphr",
    "ionkraft", "aevoloop", "project-eaden", "1komma5grad", "enpal",
    "tado", "sunfire", "sonnen", "ecoligo", "node-energy", "instagrid",
    "voltfang", "cylib", "tozero", "revena", "right-based-on-science",
    "ecoworks", "varm", "vytal", "recup", "cirplus", "reverion",
    "kraftblock", "kyon-energy", "terralayr", "twaice", "volytica",
    "nala-earth", "climatepartner", "cozero", "sustainaccount", "finn"
]

RECRUITEE_STARTUPS = [
    "cozero", "planetly", "senken", "ecolog", "vytal", "cirplus",
    "ecoligo", "voltfang", "metiundo", "thermosphr", "nalaearth",
    "enmacc", "gridscale", "rabot-charge", "octoenergy", "pulp"
]

GREENHOUSE_BOARDS = [
    "enviro", "1komma5grad", "enpal", "monta", "northvolt", "celonis",
    "personio", "flxble", "n26", "sennder", "lilium", "volocopter",
    "customcells", "sonnen", "tado", "forto", "flix", "tier", "sunfire",
    "carbmee", "instagrid", "twaice", "enpalgmbh", "osapiens"
]

LEVER_BOARDS = [
    "plan-a", "watershed", "climatiq", "sweep", "sphera", "ecovadis",
    "integritynext", "osapiens", "traceless", "gropyus", "terralayr"
]

ASHBY_BOARDS = [
    "watershed", "persefoni", "patch", "dandelion", "carbonchain",
    "focused", "marvel-fusion", "proxima-fusion", "climatiq", "plan-a",
    "nala-earth", "senken", "cozero"
]

SMARTRECRUITERS_COMPANIES = [
    "BoschGroup", "DohlerGmbH", "ZF", "Continental", "BayWaRe",
    "Schaeffler", "KnorrBremse", "Infineon", "adidas"
]


def _safe_str(val) -> str:
    if val is None:
        return ""
    if isinstance(val, list):
        return " ".join(_safe_str(x) for x in val)
    if isinstance(val, dict):
        return " ".join(_safe_str(v) for v in val.values())
    return str(val)


def matches_profile(title, location, text) -> bool:
    t = _safe_str(title)
    t_low = t.lower()
    loc = _safe_str(location).lower()
    txt = _safe_str(text)
    blob = f"{t} {txt}".lower()
    head = f"{t} {txt[:600]}".lower()

    has_topic = any(k in blob for k in TARGET_KEYWORDS)
    has_level = any(k in head for k in ROLE_LEVEL_KEYWORDS)
    is_too_senior = any(s in t_low for s in SENIORITY_BLOCKERS)
    in_de = any(g in loc or g in blob[:500] for g in GERMANY_HINTS)
    blocked_de = any(b in blob for b in FLUENT_GERMAN_BLOCKERS)

    return has_topic and has_level and in_de and not is_too_senior and not blocked_de


def fetch_infineon() -> list[dict]:
    """Direct $0 polling of Infineon Technologies career portal (Eightfold API)."""
    leads = []
    queries = ["sustainability", "energy", "environmental", "esg", "lca", "circular"]
    seen = set()
    for q in queries:
        try:
            r = requests.get(
                "https://jobs.infineon.com/api/apply/v2/jobs",
                params={
                    "domain": "infineon.com",
                    "query": q,
                    "location": "Germany",
                    "start": 0,
                    "num": 25,
                },
                timeout=15,
            )
            if r.status_code != 200:
                continue
            for j in r.json().get("positions", []):
                job_id = _safe_str(j.get("id"))
                if not job_id or job_id in seen:
                    continue
                seen.add(job_id)
                title = _safe_str(j.get("name"))
                loc = _safe_str(j.get("location"))
                desc = _safe_str(j.get("job_description")) or title
                url = _safe_str(j.get("canonicalPositionUrl")) or f"https://jobs.infineon.com/careers/job/{job_id}"
                if matches_profile(title, loc, desc):
                    ts = j.get("t_create")
                    posted = dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if isinstance(ts, (int, float)) else ""
                    leads.append({
                        "source": "Infineon Direct API ($0)",
                        "company": "Infineon Technologies",
                        "title": title,
                        "location": loc,
                        "posted": posted,
                        "url": url,
                        "snippet": re.sub(r"<[^>]+>", " ", desc)[:300].strip(),
                    })
        except Exception:
            continue
    return leads


def fetch_personio_startups() -> list[dict]:
    """Direct $0 polling of German climate/sustainability startups using Personio XML feeds."""
    leads = []
    for slug in PERSONIO_STARTUPS:
        for tld in ("de", "com"):
            try:
                r = requests.get(
                    f"https://{slug}.jobs.personio.{tld}/xml",
                    timeout=10,
                )
                if r.status_code != 200 or "<position>" not in r.text:
                    continue
                root = ET.fromstring(r.text)
                for pos in root.findall(".//position"):
                    job_id = _safe_str(pos.findtext("id"))
                    title = _safe_str(pos.findtext("name"))
                    loc = _safe_str(pos.findtext("office")) or "Germany"
                    created = _safe_str(pos.findtext("createdAt"))[:10]
                    desc_parts = [
                        _safe_str(d.text)
                        for d in pos.findall(".//jobDescription/value")
                    ]
                    desc = re.sub(r"<[^>]+>", " ", " ".join(desc_parts))
                    url = (
                        f"https://{slug}.jobs.personio.{tld}/job/{job_id}"
                        if job_id
                        else f"https://{slug}.jobs.personio.{tld}/"
                    )
                    if matches_profile(title, loc, desc):
                        leads.append({
                            "source": "Personio Startup Feed ($0)",
                            "company": slug,
                            "title": title,
                            "location": loc,
                            "posted": created,
                            "url": url,
                            "snippet": desc[:300].strip(),
                        })
                break
            except Exception:
                continue
    return leads


def fetch_recruitee_startups() -> list[dict]:
    """Direct $0 polling of European/German startups using Recruitee public JSON feeds."""
    leads = []
    for slug in RECRUITEE_STARTUPS:
        try:
            r = requests.get(
                f"https://{slug}.recruitee.com/api/offers/",
                timeout=10,
            )
            if r.status_code != 200:
                continue
            for j in r.json().get("offers", []):
                if j.get("status") not in (None, "published"):
                    continue
                title = _safe_str(j.get("title"))
                loc = _safe_str(j.get("location")) or _safe_str(j.get("city")) or "Germany"
                desc = re.sub(
                    r"<[^>]+>",
                    " ",
                    f"{_safe_str(j.get('description'))} {_safe_str(j.get('requirements'))}",
                )
                url = _safe_str(j.get("careers_url")) or _safe_str(j.get("careers_apply_url"))
                if matches_profile(title, loc, desc):
                    leads.append({
                        "source": "Recruitee Startup API ($0)",
                        "company": _safe_str(j.get("company_name")) or slug,
                        "title": title,
                        "location": loc,
                        "posted": _safe_str(j.get("published_at") or j.get("created_at"))[:10],
                        "url": url,
                        "snippet": desc[:300].strip(),
                    })
        except Exception:
            continue
    return leads


def fetch_greenhouse() -> list[dict]:
    leads = []
    for slug in GREENHOUSE_BOARDS:
        try:
            r = requests.get(
                f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
                timeout=15,
            )
            if r.status_code != 200:
                continue
            for j in r.json().get("jobs", []):
                title = _safe_str(j.get("title"))
                loc = _safe_str((j.get("location") or {}).get("name"))
                content = re.sub(r"<[^>]+>", " ", _safe_str(j.get("content")))
                if matches_profile(title, loc, content):
                    leads.append({
                        "source": "Greenhouse Public API ($0)",
                        "company": slug,
                        "title": title,
                        "location": loc,
                        "posted": _safe_str(j.get("updated_at"))[:10],
                        "url": _safe_str(j.get("absolute_url")),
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
                timeout=15,
            )
            if r.status_code != 200:
                continue
            for j in r.json():
                title = _safe_str(j.get("text"))
                loc = _safe_str((j.get("categories") or {}).get("location"))
                desc = _safe_str(j.get("descriptionPlain"))
                if matches_profile(title, loc, desc):
                    ts = j.get("createdAt")
                    posted = dt.datetime.fromtimestamp(ts / 1000).strftime("%Y-%m-%d") if ts else ""
                    leads.append({
                        "source": "Lever Public API ($0)",
                        "company": slug,
                        "title": title,
                        "location": loc,
                        "posted": posted,
                        "url": _safe_str(j.get("hostedUrl")),
                        "snippet": desc[:300].strip(),
                    })
        except Exception:
            continue
    return leads


def fetch_ashby() -> list[dict]:
    leads = []
    for slug in ASHBY_BOARDS:
        try:
            r = requests.get(
                f"https://api.ashbyhq.com/posting-api/job-board/{slug}",
                timeout=15,
            )
            if r.status_code != 200:
                continue
            for j in r.json().get("jobs", []):
                title = _safe_str(j.get("title"))
                loc = _safe_str(j.get("location"))
                desc = re.sub(r"<[^>]+>", " ", _safe_str(j.get("descriptionHtml")))
                if matches_profile(title, loc, desc):
                    leads.append({
                        "source": "Ashby Public API ($0)",
                        "company": slug,
                        "title": title,
                        "location": loc,
                        "posted": _safe_str(j.get("publishedAt"))[:10],
                        "url": _safe_str(j.get("jobUrl")),
                        "snippet": desc[:300].strip(),
                    })
        except Exception:
            continue
    return leads


def fetch_smartrecruiters() -> list[dict]:
    leads = []
    for company in SMARTRECRUITERS_COMPANIES:
        for q in ("sustainability", "energy", "esg"):
            try:
                r = requests.get(
                    f"https://api.smartrecruiters.com/v1/companies/{company}/postings",
                    params={"country": "de", "q": q, "limit": 50},
                    timeout=15,
                )
                if r.status_code != 200:
                    continue
                for j in r.json().get("content", []):
                    title = _safe_str(j.get("name"))
                    loc_obj = j.get("location") or {}
                    loc = f"{_safe_str(loc_obj.get('city'))}, {_safe_str(loc_obj.get('country'))}".strip(", ")
                    if matches_profile(title, loc, title):
                        ref_id = _safe_str(j.get("id"))
                        leads.append({
                            "source": "SmartRecruiters Public API ($0)",
                            "company": _safe_str((j.get("company") or {}).get("name")) or company,
                            "title": title,
                            "location": loc,
                            "posted": _safe_str(j.get("releasedDate"))[:10],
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
        "Sustainability",
        "ESG",
        "Life Cycle Assessment",
        "Energieeffizienz Ingenieur",
        "Circular Economy",
    ]
    for q in queries:
        try:
            r = requests.get(
                "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobs",
                headers=headers,
                params={"was": q, "veroeffentlichtseit": 3, "size": 25},
                timeout=15,
            )
            if r.status_code != 200:
                continue
            for j in r.json().get("stellenangebote", []):
                title = _safe_str(j.get("titel"))
                employer = _safe_str(j.get("arbeitgeber"))
                loc = _safe_str((j.get("arbeitsort") or {}).get("ort")) or "Germany"
                ref = _safe_str(j.get("refnr"))
                url = _safe_str(j.get("externeUrl")) or f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{ref}"
                if matches_profile(title, loc, f"{title} {employer}"):
                    leads.append({
                        "source": "Bundesagentur API ($0)",
                        "company": employer,
                        "title": title,
                        "location": loc,
                        "posted": _safe_str(j.get("aktuelleVeroeffentlichungsdatum"))[:10],
                        "url": url,
                        "snippet": f"{title} — {employer} ({loc})",
                    })
        except Exception:
            continue
    return leads


def run_apify_actor(actor_id: str, payload: dict, token: str) -> list[dict]:
    try:
        url = f"https://api.apify.com/v2/actors/{actor_id}/run-sync-get-dataset-items"
        r = requests.post(url, params={"token": token}, json=payload, timeout=180)
        if r.status_code in (200, 201):
            data = r.json()
            return data if isinstance(data, list) else []
    except Exception:
        pass
    return []


def fetch_apify_leads(token: str) -> list[dict]:
    """
    Job-listing aggregator websites ONLY — rotated by day-of-week to stay inside
    Apify's $5/month Free Plan:
      - Mon(0)/Wed(2)/Fri(4): LinkedIn DE (30) + StepStone DE (35)
      - Tue(1)/Thu(3)/Sat(5): Indeed DE (25) + XING DE (30)
      - Sun(6):               LinkedIn DE (30) + Wellfound Startups DE (25)
    """
    leads = []
    weekday = dt.date.today().weekday()
    linkedin_actor = os.environ.get("APIFY_LINKEDIN_ACTOR", "bebity~linkedin-jobs-scraper").strip()

    # 1. LinkedIn DE (Mon/Wed/Fri/Sun, cap 30/run)
    if weekday in (0, 2, 4, 6):
        for item in run_apify_actor(
            linkedin_actor,
            {
                "title": "Sustainability OR ESG OR LCA OR Energy OR Circular Economy",
                "location": "Germany",
                "rows": 30,
                "publishedAt": "r259200",
            },
            token,
        ):
            title = _safe_str(item.get("title") or item.get("jobTitle"))
            loc = _safe_str(item.get("location")) or "Germany"
            desc = _safe_str(item.get("description") or item.get("descriptionText"))
            url = _safe_str(item.get("jobUrl") or item.get("applyUrl") or item.get("url"))
            if matches_profile(title, loc, desc):
                leads.append({
                    "source": "Apify: LinkedIn DE",
                    "company": _safe_str(item.get("companyName") or item.get("company")),
                    "title": title,
                    "location": loc,
                    "posted": _safe_str(item.get("publishedAt") or item.get("postedTime"))[:10],
                    "url": url,
                    "snippet": desc[:300].strip(),
                })

    # 2. StepStone DE (Mon/Wed/Fri, cap 35/run)
    if weekday in (0, 2, 4):
        for item in run_apify_actor(
            "unfenced-group~stepstone-de-scraper",
            {
                "keyword": "Sustainability OR Nachhaltigkeit OR ESG OR LCA",
                "country": "DE",
                "maxItems": 35,
            },
            token,
        ):
            title = _safe_str(item.get("title"))
            loc = _safe_str(item.get("location")) or "Germany"
            desc = _safe_str(item.get("description"))
            if matches_profile(title, loc, desc):
                leads.append({
                    "source": "Apify: StepStone DE",
                    "company": _safe_str(item.get("company")),
                    "title": title,
                    "location": loc,
                    "posted": _safe_str(item.get("datePosted"))[:10],
                    "url": _safe_str(item.get("url")),
                    "snippet": desc[:300].strip(),
                })

    # 3. Indeed DE (Tue/Thu/Sat, cap 25/run)
    if weekday in (1, 3, 5):
        for item in run_apify_actor(
            "mellora~indeed-germany-job-listings-scraper",
            {
                "keyword": "(Sustainability OR Nachhaltigkeit OR ESG OR LCA OR Energy)",
                "country": "DE",
                "fromDays": 3,
                "maxItems": 25,
            },
            token,
        ):
            title = _safe_str(item.get("title"))
            loc = _safe_str(item.get("location")) or "Germany"
            desc = _safe_str(item.get("description"))
            if matches_profile(title, loc, desc):
                leads.append({
                    "source": "Apify: Indeed DE",
                    "company": _safe_str(item.get("company")),
                    "title": title,
                    "location": loc,
                    "posted": _safe_str(item.get("postedAt"))[:10],
                    "url": _safe_str(item.get("url")),
                    "snippet": desc[:300].strip(),
                })

    # 4. XING DE (Tue/Thu/Sat, cap 30/run)
    if weekday in (1, 3, 5):
        for item in run_apify_actor(
            "datadesk-io~xing-jobs-scraper",
            {
                "query": "Sustainability OR Nachhaltigkeit OR ESG OR Energy",
                "location": "Germany",
                "maxJobs": 30,
            },
            token,
        ):
            title = _safe_str(item.get("title"))
            loc = _safe_str(item.get("city")) or "Germany"
            desc = _safe_str(item.get("summary")) or _safe_str(item.get("description"))
            if matches_profile(title, loc, desc):
                leads.append({
                    "source": "Apify: XING DE",
                    "company": _safe_str(item.get("employer")),
                    "title": title,
                    "location": loc,
                    "posted": _safe_str(item.get("posting_date"))[:10],
                    "url": _safe_str(item.get("apply_link")) or _safe_str(item.get("url")),
                    "snippet": desc[:300].strip(),
                })

    # 5. Wellfound Startups DE (Sun, cap 25/run)
    if weekday == 6:
        for item in run_apify_actor(
            "radeance~wellfound-job-listings-scraper",
            {
                "query": "sustainability climate energy",
                "location": "Germany",
                "postedWithinDays": 7,
                "maxItems": 25,
            },
            token,
        ):
            title = _safe_str(item.get("job_title"))
            loc = _safe_str(item.get("job_location"))
            desc = _safe_str(item.get("description"))
            if matches_profile(title, loc, desc):
                leads.append({
                    "source": "Apify: Wellfound Startups",
                    "company": _safe_str(item.get("company_name")),
                    "title": title,
                    "location": loc,
                    "posted": _safe_str(item.get("posted_at"))[:10],
                    "url": _safe_str(item.get("job_url")),
                    "snippet": desc[:300].strip(),
                })

    return leads


def push_to_google_sheet(leads: list[dict]) -> int:
    sa_path = os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]
    sheet_id = os.environ["SPREADSHEET_ID"]
    creds = Credentials.from_service_account_file(
        sa_path,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    gc = gspread.authorize(creds)
    sh = gc.open_by_key(sheet_id)
    ws = sh.worksheet("Scraped Leads")

    existing_urls = set(ws.col_values(7))  # Column G = Job URL
    today = dt.date.today().isoformat()
    new_rows = []
    for l in leads:
        url = _safe_str(l.get("url")).strip()
        if not url or url in existing_urls:
            continue
        existing_urls.add(url)
        new_rows.append([
            today,
            _safe_str(l.get("source")),
            _safe_str(l.get("company")),
            _safe_str(l.get("title")),
            _safe_str(l.get("location")),
            _safe_str(l.get("posted")),
            url,
            _safe_str(l.get("snippet")),
            "NEW",
        ])
    if new_rows:
        ws.append_rows(new_rows, value_input_option="USER_ENTERED")
    return len(new_rows)


def is_apify_enabled() -> bool:
    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token:
        return False
    flag = os.environ.get("ENABLE_APIFY", "true").strip().lower()
    return flag not in ("false", "0", "no", "off")


def main():
    direct_leads = []
    direct_leads.extend(fetch_infineon())
    direct_leads.extend(fetch_personio_startups())
    direct_leads.extend(fetch_recruitee_startups())
    direct_leads.extend(fetch_greenhouse())
    direct_leads.extend(fetch_lever())
    direct_leads.extend(fetch_ashby())
    direct_leads.extend(fetch_smartrecruiters())
    direct_leads.extend(fetch_bundesagentur())

    apify_leads = []
    if is_apify_enabled():
        apify_leads.extend(fetch_apify_leads(os.environ["APIFY_TOKEN"].strip()))

    all_leads = direct_leads + apify_leads
    added = push_to_google_sheet(all_leads)
    print(
        f"[{dt.datetime.now().isoformat()}] Direct Company/Startup feeds ($0): {len(direct_leads)} | "
        f"Apify Job Boards: {len(apify_leads)} | Appended {added} new unique leads to Scraped Leads."
    )


if __name__ == "__main__":
    main()
