# Cyber Patrolling Workbench - what is built, and what is still backend

This repo is the **front-end demo layer** for the TN Police Hackathon 2026
problem statement (Agentic AI for Cyber Patrolling & Digital Intelligence).

It is a working React + Vite app with every screen from the build prompt, filled
with seeded synthetic data. There is no backend yet: no FastAPI, no SQLite, no
Ollama call, no Playwright visit. Every number on screen comes from
`src/data.js`.

Run it: `npm install` then `npm run dev`, open http://localhost:5173.
Logins: `officer@demo.in / demo1234` (officer), `admin@demo.in / demo1234` (admin).

## Screen by screen

| Requirement | Status in this demo |
|---|---|
| Stage 0 - login, two roles, admin blocked from cases, officer blocked from settings | Built. Officer hitting Settings gets a 403 screen, admin hitting a case gets a 403 screen. Sign-in is a local check, not bcrypt yet. |
| Stage 1 - eight sidebar routes + fixed decision-support banner | Built. Upload, Complaints, Cases, Domains, Graph, Notices, Monitoring, Settings, plus an Audit log. Banner is on every page. |
| Stage 2 - upload XLSX/CSV, sheet picker, column mapping | Wired. The drop zone reads a real .csv or .xlsx through `POST /api/upload`, the officer picks the sheet and maps the complaint-text, suspect, district and date columns, and Upload writes the rows into `complaints` with their pattern-extracted indicators. |
| Stage 3 - indicator extraction, three passes, method + confidence | Shown per complaint: extracted indicators with type, raw value, normalised value, method (pattern / nlp / llm) and confidence. Static seeded output. |
| Stage 4 - correlation into cases with a named shared key | Built. Cases list shows the shared key, member complaints, combined indicators and risk level. Domains carry status labels (New, Previously Reported, Blacklisted, Under Monitoring, Previously Actioned, Whitelisted). |
| Stage 5 - site visit and evidence capture | Domain page shows the evidence card: requested URL, final URL, redirect count, HTTP status, access time, page title, screenshot placeholder, SHA-256. Fields are seeded. |
| Stage 6 - intel, blacklist, payment intel, 16 red flags, scoring, why-this-score, classification | Built. Domain detail has domain intel, payment intelligence (mode, gateway, beneficiary visible, anonymous transfer, unauthorised gateway, action), the full red flag list by category with weights and snippets, the score with red flag count, applicable criteria, risk percentage, risk band and the why-this-score panel with each fired flag, its weight and its snippet, plus AI-recommended classification with confidence and Accept / Modify / Reject. |
| Stage 6 - graph of domains, IPs, payment identifiers, complaints | Built, hand-drawn SVG force layout: shared hosting, nameserver, redirect and payment-use edges, cluster panel with members. A click on a node fills the side panel with that node and its links, the four type chips filter the graph, and Open case opens the case detail. |
| Stage 7 - verification, notice, monitoring, export | Verification actions built on the domain page. Notices screen with the Section 79(3)(b) preview; DOCX and PDF generate a real file on the server and download it, and an unverified domain is refused with a 409. Monitoring re-checks every watched domain, diffs the eight watched fields against the previous run and raises one alert per change. Export buttons download real files. |
| Stage 8 - DEMO_MODE flag and "Demo data" header | Header shows "Demo data" and "Local model llama3.1:8b - running". The flag itself lives in the backend. |
| Add-on 1 - editing (indicators, cases, flags, weights, notice text, watch list) | Flag confirm/dismiss and Accept/Modify/Reject are on the domain page. Weight editing is in Settings. Merge/split cases and notice text editing are not built yet. |
| Add-on 2 - anti-analysis detection and "What the site hid" card | Anti-analysis flags are in the red flag list under their own category and feed the score. The separate "What the site hid" card is not built yet. |

## What is deliberately fake

- All 40 complaints, 8 domains, 6 cases and every enrichment value are synthetic.
- Evidence screenshots are placeholders, not real captures.
- "AI recommendation" labels are static text. No model is called.
- Nothing leaves the machine. There are no network requests at all.

## Next step

The FastAPI + SQLite + Ollama service from the build prompt sits behind this
unchanged: same table names, same fields. Replace `src/data.js` with fetches and
each screen keeps working.
