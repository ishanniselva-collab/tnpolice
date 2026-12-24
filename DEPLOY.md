# Deploy the workbench as one service

One container, one URL. FastAPI serves the React build at `/` and the API at
`/api/*`, so there is nothing to point at a second host and no CORS to set up.
SQLite stays inside the container.

Files that make this work:

| File | What it does |
|---|---|
| `Dockerfile` | Node stage runs `npm ci && npm run build`; Python stage installs `requirements.txt` and serves `dist/` + `/api` |
| `start.sh` | Seeds the SQLite file on first boot if it is missing, then runs uvicorn on `$PORT` at `0.0.0.0` |
| `render.yaml` | Render Blueprint: one Docker web service on the free instance type |
| `.dockerignore` | Keeps `node_modules`, `dist`, `.venv` and the local DB out of the image |
| `app/frontend.py` | Mounts `dist/` at `/` with an index.html fallback, after all `/api` routes |
| `app/serve.py` | Deploy entry point: `app.main:app` plus the front end, so `app/main.py` is untouched |
| `src/api.js` | Calls `/api/...` on its own origin when there is no `VITE_API_BASE` |

## What it costs

Render **Free** web service: **$0/month, no credit card**. Included: 750
instance hours per workspace per month, HTTPS on an `onrender.com` URL, and the
Docker runtime. Two limits that matter for a demo:

- It **spins down after 15 minutes without traffic** and takes about a minute to
  wake. Open the URL once a few minutes before you present so the judges do not
  watch a loading page.
- The filesystem is **ephemeral**. A free instance cannot attach a persistent
  disk, so the SQLite file is wiped on every redeploy, restart and spin-down.
  `start.sh` re-seeds it on the next boot, so the app always comes back with the
  full demo data. Anything you typed during the demo (a new case, a
  verification, extra audit rows) is gone after that.

Render sometimes asks for a card for verification even on free services. If that
happens, Railway (below) has the same free-to-start story.

## Render, click by click

1. Push the branch with these files to GitHub. Nothing here needs `main`.
2. Go to <https://render.com> and sign up with GitHub (no payment details).
3. Dashboard → **New** → **Blueprint**. Pick the repo, keep the branch, click
   **Apply**. Render reads `render.yaml`: Docker, free plan, health check
   `/api/health`.
   No blueprint? **New** → **Web Service** → pick the repo → Language **Docker**
   → Instance Type **Free** → Health Check Path `/api/health` → **Deploy**.
4. The first build takes about 4-6 minutes (Node install, Vite build, pip
   install). Watch the log for `[start] ... seeding it from data/demo/*.json`
   then `Uvicorn running on http://0.0.0.0:10000`.
5. Open the URL Render shows, for example
   `https://cyber-patrolling-workbench.onrender.com`. If the name was taken you
   get a suffix; the URL is on the service page under the name.

The first request after a spin-down shows Render's loading page for about a
minute. That is the free tier waking up, not a broken deploy.

### The two logins

| Email | Password | Role |
|---|---|---|
| `officer@demo.in` | `demo1234` | officer: complaints, cases, domains, graph, notices, monitoring, verifications |
| `admin@demo.in` | `demo1234` | admin: settings, audit export (other screens answer 403 by design) |

Both are seeded by `seed.py`; the passwords are bcrypt hashes in the `users`
table, not plain text in the image.

### The one thing that resets

`CPW_DB=/data/workbench.db` (set in the Dockerfile). On a free instance `/data`
lives inside the container, so the file disappears on redeploy, restart or
spin-down, and `start.sh` seeds it again on the next boot. **Nothing to do by
hand.**

To force a fresh seed while it is running: Dashboard → **Manual Deploy** →
**Deploy latest commit** (or **Restart service**). The new container starts with
no database and seeds it. Locally the same reset is `python3 seed.py`.

On a **paid** instance you can keep the data: add a disk mounted at `/data`
(`render.yaml` has the block, commented out). Then the file survives deploys and
`start.sh` skips seeding because the file is already there.

## Railway instead (also free to start, and it can keep the data)

Railway's Free plan is $0 with $5 of usage a month, no card, and it allows a
0.5 GB volume, so the SQLite file can survive there.

1. <https://railway.app> → **New Project** → **Deploy from GitHub repo**.
2. Railway finds the `Dockerfile` and builds it. Nothing else to configure; it
   injects `PORT` and the container binds `0.0.0.0`.
3. **+ Create** → **Volume** → mount at `/data`, then redeploy. The database now
   survives restarts.
4. **Settings** → **Networking** → **Generate Domain** for the public URL.

## Fly.io as a third option (not free)

Fly has no free tier now: the smallest always-on machine is about $2.19/month
plus $0.15/GB of volume, and a card is required.

    fly launch --dockerfile Dockerfile      # keep the generated fly.toml
    fly volumes create workbench_data --size 1
    # in fly.toml: [mounts] source = "workbench_data"  destination = "/data"
    fly deploy

`CPW_DB=/data/workbench.db` is already set in the image, so the volume is all
the extra configuration needed.

## One thing to check before you deploy

The image installs `requirements.txt` exactly as it is in the branch, so every
runtime import has to be listed there - including `python-multipart` if the
upload endpoint is in this build. If `pip install -r requirements.txt` works in
the local venv and `uvicorn app.serve:app` starts, the image will start too.

## Run the single-service build locally

Same shape as production, one port:

    npm ci
    npm run build
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    python3 seed.py
    ./start.sh                  # or: uvicorn app.serve:app --port 8000

Open <http://127.0.0.1:8000>. With Docker installed it is just:

    docker build -t workbench .
    docker run -p 8000:8000 workbench

The two-terminal development flow is unchanged: `uvicorn app.main:app --reload
--port 8000` plus `npm run dev` on 5173 (no build, no front end mounted), where the client talks to
`http://127.0.0.1:8000` directly. `VITE_API_BASE` overrides the API base for a
build served from somewhere else.
