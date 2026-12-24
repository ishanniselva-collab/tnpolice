-- Cyber Patrolling Workbench - SQLite schema (local only)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  email         TEXT NOT NULL UNIQUE,
  name          TEXT NOT NULL,
  role          TEXT NOT NULL CHECK (role IN ('officer','admin')),
  password_hash TEXT NOT NULL,
  created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
  token      TEXT PRIMARY KEY,
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS complaints (
  id            TEXT PRIMARY KEY,
  received_date TEXT NOT NULL,
  district      TEXT NOT NULL,
  category      TEXT NOT NULL,
  crime_info    TEXT NOT NULL,
  suspect       TEXT,
  status        TEXT NOT NULL,
  domain        TEXT,
  source_file   TEXT,
  created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS indicators (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  complaint_id      TEXT NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
  type              TEXT NOT NULL,
  raw_value         TEXT NOT NULL,
  normalised_value  TEXT NOT NULL,
  extraction_method TEXT NOT NULL CHECK (extraction_method IN ('pattern','nlp','llm')),
  confidence        REAL NOT NULL,
  created_at        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_indicators_complaint ON indicators(complaint_id);

CREATE TABLE IF NOT EXISTS domains (
  domain        TEXT PRIMARY KEY,
  status        TEXT NOT NULL,
  registered_on TEXT,
  resolved_ip   TEXT,
  nameserver    TEXT,
  asn           TEXT,
  hosting       TEXT,
  certificate   TEXT,
  first_seen    TEXT,
  last_seen     TEXT,
  created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cases (
  id         TEXT PRIMARY KEY,
  shared_key TEXT NOT NULL,
  key_type   TEXT NOT NULL,
  risk_level TEXT NOT NULL,
  note       TEXT,
  opened_at  TEXT NOT NULL,
  opened_by  TEXT
);

CREATE TABLE IF NOT EXISTS case_members (
  case_id      TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  complaint_id TEXT NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
  added_at     TEXT NOT NULL,
  PRIMARY KEY (case_id, complaint_id)
);

CREATE TABLE IF NOT EXISTS evidence (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  domain          TEXT NOT NULL REFERENCES domains(domain) ON DELETE CASCADE,
  requested_url   TEXT,
  final_url       TEXT,
  redirect_count  INTEGER,
  http_status     INTEGER,
  accessed_at     TEXT,
  page_title      TEXT,
  payment_page    TEXT,
  login_page      TEXT,
  screenshot_ref  TEXT,
  screenshot_sha256 TEXT,
  html_sha256     TEXT,
  files_captured  INTEGER,
  capture_method  TEXT,
  notes           TEXT
);

CREATE TABLE IF NOT EXISTS domain_intel (
  domain              TEXT PRIMARY KEY REFERENCES domains(domain) ON DELETE CASCADE,
  registrar           TEXT,
  registered_on       TEXT,
  registrant_privacy  TEXT,
  asn                 TEXT,
  hosting             TEXT,
  nameserver          TEXT,
  resolved_ip         TEXT,
  certificate         TEXT,
  country             TEXT,
  analyst_risk        TEXT,
  last_checked        TEXT
);

CREATE TABLE IF NOT EXISTS blacklist_entries (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  domain    TEXT NOT NULL REFERENCES domains(domain) ON DELETE CASCADE,
  source    TEXT NOT NULL,
  listed_on TEXT,
  reason    TEXT,
  reference TEXT
);

CREATE TABLE IF NOT EXISTS payment_findings (
  id                     INTEGER PRIMARY KEY AUTOINCREMENT,
  domain                 TEXT NOT NULL REFERENCES domains(domain) ON DELETE CASCADE,
  mode                   TEXT NOT NULL,
  identifier             TEXT,
  identifier_type        TEXT,
  gateway                TEXT,
  beneficiary_visible    TEXT,
  anonymous_transfer     TEXT,
  unauthorised_gateway   TEXT,
  action_recommended     TEXT,
  source                 TEXT,
  inspected_at           TEXT
);

CREATE TABLE IF NOT EXISTS red_flags (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  label          TEXT NOT NULL UNIQUE,
  category       TEXT NOT NULL CHECK (category IN ('domain','content','payment','intel')),
  default_weight INTEGER NOT NULL,
  description    TEXT
);

CREATE TABLE IF NOT EXISTS domain_red_flags (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  domain      TEXT NOT NULL REFERENCES domains(domain) ON DELETE CASCADE,
  flag_id     INTEGER NOT NULL REFERENCES red_flags(id) ON DELETE CASCADE,
  fired       INTEGER NOT NULL DEFAULT 0,
  weight      INTEGER NOT NULL,
  snippet     TEXT,
  source      TEXT,
  confirmed   INTEGER NOT NULL DEFAULT 1,
  confirmed_by TEXT,
  confirmed_at TEXT,
  UNIQUE (domain, flag_id)
);

CREATE TABLE IF NOT EXISTS scores (
  id                  INTEGER PRIMARY KEY AUTOINCREMENT,
  domain              TEXT NOT NULL UNIQUE REFERENCES domains(domain) ON DELETE CASCADE,
  red_flag_count      INTEGER NOT NULL,
  applicable_criteria INTEGER NOT NULL,
  weighted_score      INTEGER NOT NULL,
  applicable_weight   INTEGER NOT NULL,
  risk_percentage     INTEGER NOT NULL,
  risk_level          TEXT NOT NULL,
  scored_at           TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS classifications (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  domain     TEXT NOT NULL REFERENCES domains(domain) ON DELETE CASCADE,
  category   TEXT NOT NULL,
  confidence REAL NOT NULL,
  rank       INTEGER NOT NULL,
  status     TEXT NOT NULL DEFAULT 'pending',
  created_at TEXT NOT NULL,
  decided_by TEXT,
  decided_at TEXT
);

CREATE TABLE IF NOT EXISTS verifications (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  domain            TEXT NOT NULL REFERENCES domains(domain) ON DELETE CASCADE,
  action            TEXT NOT NULL CHECK (action IN ('accept','reject','modify','further_examination','benign','false_positive')),
  classification_id INTEGER REFERENCES classifications(id),
  final_category    TEXT,
  verifier          TEXT NOT NULL,
  verified_at       TEXT NOT NULL,
  note              TEXT
);

CREATE TABLE IF NOT EXISTS notices (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  domain         TEXT NOT NULL REFERENCES domains(domain) ON DELETE CASCADE,
  template       TEXT NOT NULL,
  category       TEXT,
  status         TEXT NOT NULL,
  body           TEXT,
  evidence_refs  TEXT,
  created_at     TEXT NOT NULL,
  generated_by   TEXT,
  docx_path      TEXT,
  pdf_path       TEXT
);

CREATE TABLE IF NOT EXISTS monitoring_runs (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  domain         TEXT NOT NULL REFERENCES domains(domain) ON DELETE CASCADE,
  last_check     TEXT,
  next_check     TEXT,
  changed_fields TEXT,
  alert          INTEGER NOT NULL DEFAULT 0,
  checked_by     TEXT,
  -- JSON of the eight watched fields as observed at this check. The next
  -- re-check diffs against it, so a change is detected once and not repeated.
  snapshot       TEXT
);

CREATE TABLE IF NOT EXISTS alerts (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  domain       TEXT NOT NULL REFERENCES domains(domain) ON DELETE CASCADE,
  field        TEXT NOT NULL,
  was          TEXT,
  now          TEXT,
  at           TEXT NOT NULL,
  acknowledged INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS settings (
  key        TEXT PRIMARY KEY,
  value      TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  updated_by TEXT
);

CREATE TABLE IF NOT EXISTS audit_log (
  id     INTEGER PRIMARY KEY AUTOINCREMENT,
  ts     TEXT NOT NULL,
  actor  TEXT NOT NULL,
  role   TEXT,
  action TEXT NOT NULL,
  entity TEXT,
  detail TEXT,
  outcome TEXT NOT NULL DEFAULT 'ok'
);
CREATE INDEX IF NOT EXISTS idx_audit_ts ON audit_log(ts);

-- Append-only: no UPDATE or DELETE path exists on audit_log.
CREATE TRIGGER IF NOT EXISTS audit_log_no_update
BEFORE UPDATE ON audit_log
BEGIN
  SELECT RAISE(ABORT, 'audit_log is append-only');
END;

CREATE TRIGGER IF NOT EXISTS audit_log_no_delete
BEFORE DELETE ON audit_log
BEGIN
  SELECT RAISE(ABORT, 'audit_log is append-only');
END;
