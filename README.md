# JobSetu

JobSetu collects Indian government, banking, defence, railway, and PSU job notifications from verified official sources, sorts them by qualification and field, explains eligibility in plain words, and sends visitors directly to the official application page.

> **Important:** JobSetu is not an official government website. It never accepts applications or fees, and every listing links back to the official portal.

---

## Architecture (No Database Required)

- **Website (`web/`):** Static Next.js (App Router, TypeScript, static export to `web/out/`) + Tailwind CSS, hosted on **Cloudflare Pages**. All filtering, age calculation (in IST), eligibility checks, Saved/Applied lists (`localStorage`), and `.ics` calendar reminders run in the browser.
- **Data in Git (`data/`):**
  - `data/pending/` — JSON items awaiting review (from scraper + Groq AI)
  - `data/jobs/` — approved job JSON files read by the website build
  - `data/rejected/` — rejected items (won't reappear unless source file changes)
  - `data/state/` — seen links/hashes, run logs, deferred notices, Groq quota tracking
- **Pipeline (`scraper/`):** Python (`requests`, `BeautifulSoup`, `Playwright`, `PyMuPDF`, `Tesseract OCR`, `Pydantic`) + fast offline rule-based PDF extraction (`local_extractor.py`, zero API or job-count limits) + **optional** Groq AI extraction (`openai/gpt-oss-120b` with ~4,500-token keyword-selected PDF sections and RPM/RPD/TPM/TPD rate limiting).
- **Local review tool (`admin/`):** FastAPI web UI bound strictly to `127.0.0.1:8000` (never deployed publicly).
- **Automation (`.github/workflows/`):**
  - `scrape.yml` runs every 6 hours and on demand, commits new `data/pending/` & `data/state/` updates with `[skip ci]` (does **not** trigger a site rebuild).
  - `deploy.yml` runs only when `data/jobs/` or `web/` changes on `main`, runs tests + `npm run build`, and deploys `web/out` to Cloudflare Pages. *(Telegram notifications are currently disabled and not included in this build.)*

---

## 1. Initial Setup (Local Computer)

### Website (Node.js 22+)

```powershell
cd web
npm install
npm test
npm run typecheck
npm run lint
```

Preview locally with sample data (`http://localhost:3000`):

```powershell
cd web
npm run dev
```

> **Production Build Guard:** `npm run build` automatically fails if any JSON file in `data/jobs/` has `"is_sample": true`. To preview a static export with sample jobs locally, use `npm run build:preview`. Before deploying live jobs, delete or replace the sample JSON files in `data/jobs/`.

### Python Pipeline & Local Admin (Python 3.12 + Tesseract OCR)

1. Copy `.env.example` to `.env` (never commit `.env` to Git):
   ```powershell
   copy .env.example .env
   ```
   Fill in:
   - `JOBSETU_CONTACT_EMAIL` (sent politely in the scraper `User-Agent`)
   - `GROQ_API_KEY` (keep secret; in GitHub, add under **Settings → Secrets and variables → Actions**)
   - `GROQ_MODEL` (defaults to `openai/gpt-oss-120b`)
2. Create/activate `.venv` and install Python packages:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. Make sure Tesseract OCR (`eng` + `hin` traineddata) is installed. On Windows, `data/state/tessdata/` is auto-detected if present.
4. Run all Python offline tests (uses saved fixtures in `tests/fixtures/`, never live sites or Groq quota):
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```

---

## 2. Daily Review & Publishing Workflow

1. **Collect new notices** (runs automatically every 6 hours via GitHub Actions `scrape.yml`, or run locally with one command if a portal blocks GitHub's servers):
   ```powershell
   git pull
   .\.venv\Scripts\python.exe -m scraper.run
   ```
   - Run **without Groq AI** (fast offline PDF extraction, zero rate limits or job caps): `.\.venv\Scripts\python.exe -m scraper.run --no-ai` (or set `GROQ_ENABLED=false` in `.env` — this is also the default in GitHub Actions `scrape.yml`).
   - Run a single source: `.\.venv\Scripts\python.exe -m scraper.run --source ssc --no-ai`
   - Optional Groq AI mode: if `GROQ_ENABLED=true` and Groq hits a daily or per-minute limit, unfinished notices are saved in `data/state/deferred_notices.json` and automatically retried on the next run.

2. **Start the local review tool** (`127.0.0.1` only):
   ```powershell
   .\.venv\Scripts\python.exe -m admin.run
   ```
   Open **http://127.0.0.1:8000**.

3. **Review items in Pending / Needs fixing:**
   - Compare the source PDF and extracted text on the left with the editable form on the right.
   - Any field flagged `Check` must be verified against the PDF (or click **Open original page**).
   - For corrigenda/date extensions, check the **Old vs New** diff table.
   - Click **Save draft**, **Needs fixing**, **Reject** (stores hash so it stays skipped unless the official file changes), or **Approve** (moves the job JSON into `data/jobs/`).

4. **Publish:**
   - Click **Publish** in the top-right bar of the Admin UI to preview the exact changed files in `data/jobs/` and `data/sources-status.json`, then click **Commit & Push changes**.
   - GitHub Actions (`deploy.yml`) will test, build `web/out`, and deploy to Cloudflare Pages automatically.

---

## 3. GitHub & Cloudflare Pages Setup (Free Tier)

1. Push this repository to GitHub (keep `.env` out of Git).
2. In GitHub **Settings → Secrets and variables → Actions**:
   - **Secrets:**
     - `GROQ_API_KEY` *(optional)* — only needed if you set `GROQ_ENABLED=true`
     - `JOBSETU_CONTACT_EMAIL` — your contact email for the scraper User-Agent
     - `CLOUDFLARE_API_TOKEN` — Cloudflare API token with **Account → Cloudflare Pages → Edit** permission
     - `CLOUDFLARE_ACCOUNT_ID` — your Cloudflare Account ID
   - **Variables (optional):**
     - `GROQ_ENABLED` — defaults to `false` (runs fast offline PDF rule extraction without AI limits; set to `true` to use Groq)
     - `CLOUDFLARE_PAGES_PROJECT` — defaults to `jobsetu`
     - `NEXT_PUBLIC_SITE_URL` — your live Cloudflare Pages or custom domain URL (e.g. `https://jobsetu.pages.dev`)
     - `GROQ_MODEL` — defaults to `openai/gpt-oss-120b`
3. In Cloudflare Dashboard → **Workers & Pages**, create the Pages project (`jobsetu`) or let `wrangler pages deploy` publish to it.

---

## 4. Adding a New Source

1. Check the official organization website (and for PSUs, verify category against the Department of Public Enterprises list at `dpe.gov.in` twice a year).
2. Add or edit an entry in `scraper/sources.yaml` with:
   - `id`, `name`, `category`, `employer_type`, `psu_category` (if PSU), `start_url`, `allowed_domains`, and `default_fields`.
   - Set `adapter: careers` (uses the shared careers page finder `scraper/sources/careers.py`, set `uses_js: true` only if the careers page requires JavaScript).
   - Enable **one source at a time** (`enabled: true`). On its first run, the pipeline automatically skips already-closed/old notices so Groq quota isn't wasted.
3. Run `.\.venv\Scripts\python.exe -c "from scraper.pipeline.config import sync_sources_status_from_yaml; sync_sources_status_from_yaml()"` so the website's **Sources we cover** page shows the new entry.
4. Test with `.\.venv\Scripts\python.exe -m scraper.run --source <id>` and inspect the result in `http://127.0.0.1:8000`.

---

## 5. Fixing a Broken Source

If the **Logs** tab in Admin (or `data/state/runs.json`) marks a source as `broken` (0 notices when it usually finds some) or `error`:

1. Open the source's `start_url` in a browser to see if the official portal moved, changed URLs, added a temporary maintenance banner, or introduced a CAPTCHA.
2. Check if the site is only blocking GitHub Actions' datacenter IPs: run `.\.venv\Scripts\python.exe -m scraper.run --source <id>` on your own computer.
3. If the HTML/API structure changed, save the updated HTML/JSON page into `tests/fixtures/sources/` and update the adapter (`scraper/sources/<id>.py` or `careers.py`), then re-run `pytest -v` before committing.
4. If an official site added a CAPTCHA or login wall, never bypass it — set `enabled: false` in `scraper/sources.yaml` or add jobs manually by saving the official PDF and reviewing it locally.
