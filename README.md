# Cyber Patrolling Workbench - backend

FastAPI + SQLite service behind the React mock. Everything runs on the local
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

    # terminal 1 - backend
    cd backend
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    python seed.py
    uvicorn app.main:app --reload --port 8000

    # terminal 2 - frontend (the React app in this repo)
    npm install
    npm run dev

Open http://localhost:5173. The API is on http://localhost:8000, its interactive
docs on http://localhost:8000/docs.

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

## Wiring the front end

The React app still reads `src/data.js`. To point it at this service, sign in
once with `POST /api/login`, keep the returned token, and send it as
`Authorization: Bearer <token>` on every other call. The shapes are the same
fields the screens already use:

- Domains list -> `GET /api/domains` (`domain`, `status`, `registered_on`,
  `hosting`, `risk_level`, `red_flag_count`, `applicable_criteria`).
- Domain detail -> `GET /api/domains/{domain}` (`domain_intel`,
  `blacklist_entries`, `payment_findings`, `red_flags` grouped by category,
  `score`, `classification`, `evidence`, `monitoring`, `alerts`).
- Cases -> `GET /api/cases` and `GET /api/cases/{id}`.
- Complaints -> `GET /api/complaints` and `GET /api/complaints/{id}`; the id
  contains slashes, so URL-encode it (`NCRP%2F2026%2F2412%2F88000`) or let the
  client library do it.
- Graph -> `GET /api/graph` (`nodes`, `edges`, `cluster`).
- Notices, monitoring, alerts, settings, audit -> the endpoints above.

CORS is already open for `http://localhost:5173`.

## Where the demo data came from

`data/demo/*.json` is the same synthetic content as the front end's
`src/data.js`: the six domains with their status labels and fired red flags, the
forty complaints, the six cases, the 37-flag catalogue with weights, the payment
findings, the monitoring rows and alerts, and the graph cluster. Indicators are
derived from the complaint text and the suspect field at seed time (pattern
matches for domains, phones, UPI IDs and Telegram handles, plus nlp and llm
passes for payment identifiers and shared case keys).
