# Cyber Patrolling Workbench

React front end plus the FastAPI + SQLite service behind it. Everything runs on the local
machine: one SQLite file, no cloud, no external API, and no network call at
runtime. The local language model (Ollama on `http://localhost:11434`) is
optional and is never required for the app to start or answer.

This is the demo layer for TN Police Hackathon 2026, Problem Statement 2. All
content is synthetic: six test domains, forty complaints, six cases, and no real
person, site or payment identifier.

## Run it

Needs Python 3.10 or newer and Node 18 or newer. On a Mac without Homebrew or
Xcode command line tools, install Python from the python.org macOS installer
(it does not need the command line tools).

Two terminals.

Both terminals start in the same folder, the project root (where `index.html`
and `app/` sit side by side).

    # terminal 1 - backend, keep this one running
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    python seed.py
    uvicorn app.main:app --reload --port 8000

    # terminal 2 - front end
    npm install
    npm run dev

Open http://localhost:5173. The API is on http://localhost:8000, its interactive
docs on http://localhost:8000/docs.

## Run it as one service (this is what the deploy does)

The same FastAPI process can serve the built front end, so a demo needs one
process and one URL:

    npm ci
    npm run build
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    python3 seed.py
    uvicorn app.serve:app --host 0.0.0.0 --port 8000    # or: ./start.sh

Open http://127.0.0.1:8000. `dist/` is served at `/`, every other path falls
back to `index.html`, and `/api/*` keeps answering as before. `app/serve.py` is
the only new entry point: `app.main:app` is still the API on its own, and
without a `dist/` build nothing changes, so the two-terminal flow above works
exactly as it did.

One container image does the same thing for a host:

    docker build -t workbench . && docker run -p 8000:8000 workbench

`DEPLOY.md` has the Render steps (free instance, no card), the cost, the two
logins, and what resets (the SQLite file) plus how to re-seed.

`python seed.py` rebuilds `data/workbench.db` from `data/demo/*.json` and is safe
to re-run: it replaces the file, so the append-only audit log starts clean.

### Logins

| Email | Password | Role |
|---|---|---|
| `officer@demo.in` | `demo1234` | officer - complaints, cases, domains, graph, notices, monitoring, verifications |
| `admin@demo.in` | `demo1234` | admin - settings, audit export |

Passwords are bcrypt hashes in the `users` table (cost 12). Sign-in returns a
bearer token; every other endpoint needs `Authorization: Bearer <token>`.

### Roles are enforced on the server

| Action | officer | admin |
|---|---|---|
| complaints, cases, domains, graph, notices, monitoring, alerts | yes | **403** |
| export cases, domains, alerts | yes | **403** |
| create, merge, split a case | yes | **403** |
| POST /api/verifications | yes | **403** |
| POST /api/notices/{domain}/generate | yes | **403** |
| GET /api/settings | yes | yes |
| PUT /api/settings | **403** | yes |
| GET /api/audit | yes | yes |
| GET /api/audit/export | **403** | yes |

Every sign-in, failed sign-in and blocked action is written to `audit_log`. The
log is append-only: no API path updates or deletes it, and SQLite triggers abort
any `UPDATE` or `DELETE` on the table.

## Endpoints

    POST /api/login                         {"email","password"} -> token + user
    GET  /api/me
    POST /api/logout
    GET  /api/health                        public: demo flag, banner, counts, model status
    GET  /api/complaints                    filters: district, category, status, q, limit
    GET  /api/complaints/{id}               complaint + indicators
    GET  /api/cases
    GET  /api/cases/{id}                    shared key, members, combined indicators
    POST /api/cases                         {"shared_key","key_type","risk_level","complaint_ids"}
    POST /api/cases/{id}/merge              {"case_id"} - moves that case's complaints in
    POST /api/cases/{id}/split              {"complaint_id"} - moves one complaint out
    GET  /api/domains
    GET  /api/domains/{domain}              intel, blacklist, payments, red flags, score,
                                            classification, evidence, monitoring, alerts
    GET  /api/graph                         nodes, edges, cluster
    GET  /api/notices
    POST /api/notices/{domain}/generate     needs a verified category first
    GET  /api/monitoring
    GET  /api/alerts
    GET  /api/audit                         limit, action, actor
    GET  /api/audit/export                  CSV, admin only
    GET  /api/export/cases                  ?format=csv or ?format=xlsx
    GET  /api/export/domains                ?format=csv or ?format=xlsx
    GET  /api/export/alerts                 ?format=csv or ?format=xlsx
    GET  /api/settings
    PUT  /api/settings                      weights, risk_bands, blacklist_sources, demo_mode
    POST /api/verifications                 accept | reject | modify | further_examination |
                                            benign | false_positive

## Tables

From the build prompt: `complaints`, `indicators`, `domains`, `cases`,
`case_members`, `evidence`, `domain_intel`, `blacklist_entries`,
`payment_findings`, `red_flags`, `scores`, `classifications`, `verifications`,
`notices`, `monitoring_runs`, `alerts`, `settings`, `audit_log`.

Added because the API needs them:

- `users` - the two accounts and their bcrypt hashes.
- `sessions` - bearer tokens with a 12 hour expiry.
- `domain_red_flags` - the per-domain link: which catalogue flag fired, its
  weight, the snippet the officer sees, and who confirmed it.

## Demo behaviour

- `DEMO_MODE` is on by default (`DEMO_MODE=0` to turn the flag off). `/api/health`
  and `/api/settings` report it with the "Demo data" indicator.
- The fixed banner `Decision-support only. AI outputs are recommendations and need
  human verification.` is served from `/api/health` and `/api/settings`, and is a
  constant in `app/config.py`.
- Missing values come back as `"not available"` rather than being guessed.
- No external network call is made at runtime. The only outbound socket is a
  0.25 s localhost check of Ollama when `/api/health` or `/api/settings` is read;
  if it is down the status says `not running · rules-based fallback active` and
  everything else is unaffected.
- A notice cannot be generated before an officer has verified the category
  (`409`), and every generation is audited.

### Scoring

`risk_percentage = round(sum(weights of fired flags) / sum(weights of the whole
catalogue) * 100)`, and the band comes from `risk_bands` in settings (LOW 0-30,
MEDIUM 30-55, HIGH 55-80, CRITICAL 80-100). This is the same formula the
front-end mock uses, so the numbers match. An admin can change the four category
weights in `PUT /api/settings` and every domain score is recomputed.

## The front end is wired to this service

`src/api.js` is the only place that talks to the API. The base URL is the
page's own origin in a build (calls are `/api/...`, no host to configure) and
`http://127.0.0.1:8000` under `npm run dev`; `VITE_API_BASE` overrides both, and
an empty `VITE_API_BASE` in dev sends calls through the `/api` proxy in
`vite.config.js` instead. `POST /api/login` keeps the bearer token in the module
and every other call sends `Authorization: Bearer <token>`. One function per
endpoint: `login`, `complaints`, `complaint`, `cases`, `case`, `domains`,
`domain`, `graph`, `notices`, `monitoring`, `alerts`, `audit`, `settings`,
`verify`, plus `generateNotice`, `createCase`, `mergeCase`, `splitCase`,
`exportTable` and `exportAudit`.

What the screens do now:

- Every screen reads the API. Loading and error states are per screen, a 401
  sends you back to the login form, and a 403 shows the existing role-blocked
  screen.
- Complaint ids contain slashes, so they are URL-encoded.
- If the API is unreachable, a "BACKEND NOT RUNNING" banner appears and the
  screens fall back to `src/data.js`, so a demo never shows a blank screen.
  `src/data.js` is still in the repo for exactly that.
- Export buttons download the real file (CSV or XLSX) through the API with the
  token attached. A plain link cannot send the header, so the file is fetched
  as a blob and saved by the browser.
- New case, merge and split call the API and refresh the list. Accept, Modify
  and Reject on a domain post to `/api/verifications` and the screen shows the
  saved state. DOCX and PDF on a notice call
  `POST /api/notices/{domain}/generate`; the button is only enabled once an
  officer has verified the category, and a 409 is shown in the UI.
- Settings weights are editable and Save writes them with `PUT /api/settings`,
  which recomputes every domain score.

The XLSX export needs `openpyxl`, which is in `requirements.txt`.

## Where the demo data came from

`data/demo/*.json` is the same synthetic content as the front end's
`src/data.js`: the six domains with their status labels and fired red flags, the
forty complaints, the six cases, the 37-flag catalogue with weights, the payment
findings, the monitoring rows and alerts, and the graph cluster. Indicators are
derived from the complaint text and the suspect field at seed time (pattern
matches for domains, phones, UPI IDs and Telegram handles, plus nlp and llm
passes for payment identifiers and shared case keys).
