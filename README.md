# 国内ECサイト探索システム (Japanese E-Commerce Website Discovery)

Discovers Japanese online stores from Japanese EC platforms, marketplaces and business
directories, verifies them, identifies their e-commerce platform, extracts publicly published
contact information, and presents everything in a searchable Japanese-language dashboard.

- **Frontend:** Next.js 14 (App Router) + TypeScript + Tailwind CSS
- **Backend:** Python 3.12 + FastAPI + SQLAlchemy 2
- **Database:** PostgreSQL 16
- **Background jobs:** Celery + Redis
- **Collection:** Requests + BeautifulSoup (lxml), Playwright for JavaScript-rendered pages

## Quick start

**Non-technical users:** see [START_HERE.md](START_HERE.md). Install Docker Desktop, then double-click
`Start-Windows.bat`, `Start-Mac.command` or `Start-Linux.sh`. Use the matching `Stop-*` file to shut down.

The launchers (`scripts/launcher.sh`, `scripts/launcher.ps1`):
- start Docker Desktop if it isn't running;
- create `.env` from `.env.example` with random `POSTGRES_PASSWORD` and `ADMIN_TOKEN`;
- choose free ports (`FRONTEND_PORT`, `BACKEND_PORT`, saved in `.env`);
- build and start the stack, wait for the health check, and open the browser;
- on failure, write `error-log.txt`.

Manual equivalent:

```bash
cp .env.example .env          # set POSTGRES_PASSWORD and ADMIN_TOKEN (long random values)
docker compose up -d --build
```

Ports are bound to `127.0.0.1` by default. Set `BIND_ADDRESS=0.0.0.0` in `.env` to allow access from
other machines, and only do so behind HTTPS and a firewall.

| URL | Purpose |
|---|---|
| http://localhost:3000 (`FRONTEND_PORT`) | Dashboard (ダッシュボード / 検索履歴 / ソース管理) |
| http://localhost:8000/docs (`BACKEND_PORT`) | API documentation (OpenAPI) |

The schema is created and the source catalog is seeded automatically on first start.
Sources that need credentials show exactly which key is missing. Add the keys to `.env` and run
`docker compose up -d` again.

### Local development (without Docker for the app)

```bash
# infrastructure
docker run -d --name jpdisc-db -e POSTGRES_USER=jpdisc -e POSTGRES_PASSWORD=jpdisc -e POSTGRES_DB=jpdisc -p 5432:5432 postgres:16-alpine
docker run -d --name jpdisc-redis -p 6379:6379 redis:7-alpine

# backend (backend/.env: DATABASE_URL, REDIS_URL, ADMIN_TOKEN, ...)
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium          # only if ENABLE_PLAYWRIGHT=true
.venv/bin/uvicorn app.main:app --reload --port 8000
.venv/bin/celery -A app.worker worker -Q discovery,contacts -c 4   # second terminal
.venv/bin/pytest                                                      # unit tests

# frontend
cd frontend && npm install
BACKEND_URL=http://localhost:8000 npm run dev
```

## Single-file Windows app (JPStoreDiscovery.exe)

The same application ships as one `.exe` for Windows users who should not install Docker. There is
nothing to install: double-click it, a console window shows the address, and the browser opens.
Closing the window stops the app.

| | Server / Docker | Desktop `.exe` |
|---|---|---|
| Database | PostgreSQL | SQLite file in `%LOCALAPPDATA%\JPStoreDiscovery\jpdisc.db` |
| Background jobs | Celery + Redis | Thread pools in the app process (`app/tasks.py`) |
| Frontend | Next.js server, proxies `/api` | Static export (`DESKTOP_BUILD=1`) served by FastAPI |
| JS rendering | Bundled Chromium | Microsoft Edge preinstalled on Windows (Playwright `channel="msedge"`) |
| Users | Many, shared data | One PC, local data |

Everything else is the same code: connectors, robots.txt handling, rate limits, platform detection,
contact extraction, CSV export and admin screens.

Desktop-specific behaviour:
- **Admin token:** generated on first run and handed to the browser in the URL fragment, so the admin
  screens open without typing it.
- **Interrupted work:** jobs still running when the app was closed are marked as interrupted, and
  pending contact extraction is queued again on the next start.
- **API keys:** entered on the 設定 page, which both editions have. They are stored in the
  `app_settings` table and override environment values.

**Building:** the `.github/workflows/windows-exe.yml` workflow runs on GitHub's Windows machines on
every push.
- It builds the static frontend, runs the unit tests, and packages the app with PyInstaller
  (`backend/build_desktop.py`).
- It then **runs the finished `.exe` with `--self-test`**: API, all pages, settings, CSV export,
  and rendering with Edge. A second, warning-only step runs a real MakeShop discovery job.
- Download the `.exe` from the run's **Artifacts**. Pushing a tag such as `v1.0.0` also attaches it to
  a GitHub Release.

**Local test build** (any OS; on Linux it produces a Linux binary):

```bash
cd frontend && DESKTOP_BUILD=1 npm run build
cd ../backend && pip install -r requirements-desktop.txt && python build_desktop.py
dist/JPStoreDiscovery --self-test --with-job
```

The `.exe` is not code-signed, so Windows SmartScreen warns on first start. A code-signing
certificate removes the warning for client delivery.

## Concepts

The system keeps three ideas strictly separate:

| Concept | Meaning | Where |
|---|---|---|
| **Discovery source** | Where store URLs are obtained (official showcase, API, dataset, directory) | `discovery_sources` |
| **E-commerce platform** | The technology a store runs on (MakeShop, EC-CUBE ...) | `discovered_websites.detected_platform` |
| **Discovered website** | The actual business website | `discovered_websites` |

## How discovery works

```
connector.discover()  →  normalise URL  →  dedupe (url_key)  →  verify (HTTP, robots.txt)
   →  detect platform (fingerprints)  →  save (unique constraint)  →  queue contact extraction
```

1. **Connectors** (`backend/app/connectors/catalog.py`): one class per source, each declaring only
   the discovery methods that source actually offers.
2. **Methods** (`backend/app/connectors/strategies.py`), shared by connectors:

| Method | What it uses |
|---|---|
| `showcase` | Official case-study / showcase pages published by the platform vendor (optionally rendered with Playwright) |
| `commoncrawl` | Public Common Crawl URL index, to enumerate store subdomains of hosted carts (`*.shop-pro.jp`, `*.thebase.in` …) |
| `rakuten_api` | 楽天ウェブサービス 商品検索API (shop name / URL from item results) |
| `yahoo_api` | Yahoo!ショッピング 商品検索API v3 (`hits[].seller`) |
| `gbizinfo_api` | gBizINFO 法人情報API (経済産業省), for company website URLs |
| `sitemap_directory` | Public company directory crawled through its published sitemap (アポツム) |
| `directory_fingerprint` | Company websites from the directory, kept only if their homepage matches the platform's fingerprint |
| `search_api` | Brave Search API or Google Programmable Search, with footprint queries |
| `csv_import` | CSV the user exported from a service they subscribe to (e.g. EC INSIGHT) |

3. **Platform detection** (`backend/app/platforms/detector.py`) scores host, HTML, header, cookie
   and URL signatures for all 23 Japanese platforms and 4 marketplaces. The matching evidence is
   stored and shown as a tooltip in the table.
4. **Contact extraction** (`backend/app/services/contacts.py`) opens the homepage, ranks links such
   as 特定商取引法に基づく表記 / お問い合わせ / 会社概要 / Contact, visits up to `CONTACT_MAX_PAGES`
   pages, and records:
   - the contact page;
   - whether a contact form exists;
   - the email address and the page it was published on.

### What each source can actually do (verified December 2026)

| Source | Default method(s) | Notes |
|---|---|---|
| MakeShop | showcase (~140 stores) | `makeshop.jp/main/case_study/` |
| EC-CUBE | search API, directory + fingerprint | **ec-cube.net returns HTTP 403 to automated clients, so it is not used** |
| BASE / STORES / カラーミー / おちゃのこ / らくうる / Bカート | Common Crawl, search API | No public store directory exists |
| futureshop | showcase (~370 stores, needs Playwright), search API, directory | |
| ebisumart (~80), メルカート (~100), イージーマイショップ (~25) | showcase | |
| ショップサーブ, ecbeing, ecforce, W2, Welcart, aiship, リピスト, サブスクストア, コマース21, SI Web Shopping, e-shopsカートS | search API, directory + fingerprint | Vendors publish no store URLs. Fingerprints for リピスト, サブスクストア and コマース21 are low-confidence |
| 楽天市場 / Yahoo!ショッピング | Official APIs | Need `RAKUTEN_APPLICATION_ID` + `RAKUTEN_ACCESS_KEY`, or `YAHOO_APP_ID` |
| au PAY マーケット / メルカリShops | search API only | No public seller API |
| EC INSIGHT | CSV import only | Login-only paid service with no public API |
| アポツム | sitemap directory | Slow by design (robots.txt + rate limit). Resumes where the last run stopped |
| gBizINFO | official API | Free token required |
| 技術・ストアDB (Common Crawl) | Common Crawl | Cross-platform enumeration of hosted carts |

When a source can't be used, the job fails with a clear Japanese message and appears under 検索履歴 →
取得に失敗したソース. No results are fabricated.
Possible reasons:
- a missing key;
- HTTP 403;
- robots.txt disallows access;
- the index is unavailable (Common Crawl's index server is sometimes overloaded and returns 504).

## Compliance built in

- **robots.txt** is honored with an RFC 9309 parser (`app/http/robots.py`). Python's
  `urllib.robotparser` mishandles rules like `Disallow: /company?` and wildcards.
- **Rate limiting:** per-host delay (`PER_HOST_DELAY`, default 2s, or `Crawl-delay` if larger),
  shared across worker processes through Redis. API calls are paced to each provider's limits.
- **No circumvention:** CAPTCHAs, logins and 403 responses are never worked around.
- **SSRF protection:** every host, redirects included, must resolve to a public IP.
- **Emails:**
  - Only addresses literally published on the site are recorded.
  - Nothing is ever generated from a domain name, and `info@domain` is never assumed.
  - Deliberately obfuscated addresses (`[at]`, Cloudflare email protection) are respected and not
    decoded.
  - Platform vendors' support addresses are excluded.
- **Crawler identity:** set `CRAWLER_USER_AGENT` to identify your organization honestly.
- **Legal:** before sending any marketing email to collected addresses, comply with
  特定電子メール法 (opt-in rules) and 個人情報保護法. Check each source's terms of service before
  enabling it.

## Administration

Open **ソース管理** and authenticate with `ADMIN_TOKEN`. There you can add, edit, disable or delete
sources, and edit each source's `config` JSON, which deep-merges over the connector defaults.

New Japanese platforms can be added without code changes:
- Use the `generic_platform` connector with `{"platform": "名前", "methods": [...], ...}`.
- Use `generic_directory` for any public directory, with `showcase.pages`, `link_selector`,
  `detail_link_pattern`, etc.

A brand-new access method requires a new strategy plus fingerprints in `detector.py`.

Useful config keys:
- `max_candidates`;
- `require_ec_platform` / `keep_non_ec` (directory sources);
- `methods`;
- per-method parameters (see the defaults shown in the edit dialog).

## API overview

| Method | Path | |
|---|---|---|
| GET | `/api/sources` | Source catalog with availability |
| POST/PUT/DELETE | `/api/sources[/{id}]` | Admin (header `X-Admin-Token`) |
| POST | `/api/jobs` | Start discovery `{source_id, max_candidates?}` |
| POST | `/api/jobs/import` | Multipart CSV import (`website_url`, `store_name` columns) |
| GET | `/api/jobs`, `/api/jobs/{id}` | History and progress (counters, contact progress, event log) |
| POST | `/api/jobs/{id}/cancel` | Cancel |
| GET | `/api/websites` | Filters: `q`, `platform`, `source_id`, `has_email`, `has_contact`, `status`, `job_id`, `sort`; pagination |
| GET | `/api/websites/export.csv` | Same filters. UTF-8 with BOM (Excel), formula-injection safe |
| POST | `/api/websites/{id}/recheck` | Re-run contact extraction |

## Database

Tables are `discovery_sources`, `discovered_websites` and `discovery_jobs`, with the columns from
the specification plus extension columns:
- `connector_key`, `config`, `state` (resumable cursors);
- `url_key` (unique, scheme- and www-independent dedupe key);
- `contact_status`, `has_contact_form`, `platform_evidence`;
- job counters and an event log.

Tables are created on startup (`Base.metadata.create_all`). Add Alembic before making schema
changes on a production database.
