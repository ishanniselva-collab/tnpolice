# Cyber Patrolling Workbench (mock)

A clickable front-end mock for TN Police Hackathon 2026, Problem Statement on
Agentic AI for Cyber Patrolling & Digital Intelligence.

Everything runs on seeded synthetic data. There is no backend and no network
call. This is the demo layer only: the FastAPI + SQLite service from the build
prompt can sit behind it later.

## Run

    npm install
    npm run dev

Then open http://localhost:5173

## Logins

    officer@demo.in / demo1234     officer, sees cases
    admin@demo.in   / demo1234     admin, settings and audit only, 403 on case data

## Screens

Upload, Complaints, Cases, Domains, Domain detail, Graph, Notices, Monitoring,
Settings, Audit log. Light and dark themes, toggle in the header, remembered
between reloads.

## What is deliberately fake

- All 40 complaints, 6 domains, 6 cases and every enrichment value are synthetic.
- Evidence screenshots are placeholders.
- The "AI recommendation" labels are static text; no model is called.
