# Germany Job Scout Bridge

Automated daily collector that pulls Sustainability, LCA, Circular Economy, ESG, Energy, and Mechanical Engineering student/entry-level roles in Germany from free public ATS APIs (Greenhouse, Lever, SmartRecruiters, Bundesagentur für Arbeit) and optional capped Apify actors (Indeed DE, StepStone DE, XING DE, Wellfound), then appends deduplicated rows into the `Scraped Leads` tab of your Google Sheet.

## GitHub Actions Secrets Required
Go to **Settings → Secrets and variables → Actions → New repository secret** and add:
- `GOOGLE_SERVICE_ACCOUNT_JSON` — Full contents of your Google Cloud Service Account JSON key
- `SPREADSHEET_ID` — The ID from your Google Sheet URL (`1dXU8_K6S5aHoTrHUFRhRi721n3FGs6D-OabJ3Htj68Y`)
- `ENABLE_APIFY` — `false` (free public APIs only) or `true` (enables capped Apify runs)
- `APIFY_TOKEN` — Your Apify API token (only used when `ENABLE_APIFY=true`)

## Manual Test
1. Open the **Actions** tab.
2. Select **Daily Germany Job Scout Bridge**.
3. Click **Run workflow**.
