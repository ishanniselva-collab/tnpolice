import React, { useState, useEffect, useMemo, useRef, useContext, createContext } from 'react'
import {
  complaints as demoComplaints,
  cases as demoCases,
  domains as demoDomains,
  stats as demoStats
} from './data.js'
import api from './api.js'

// The two seeded accounts, kept only so a demo can still sign in when the
// backend is not running. When it is running, POST /api/login decides.
const USERS = [
  { email: 'officer@demo.in', password: 'demo1234', name: 'R. Priya', role: 'OFFICER' },
  { email: 'admin@demo.in', password: 'demo1234', name: 'K. Anand', role: 'ADMIN' }
]

const NAV = [
  ['inbox', 'Upload', '↑'],
  ['complaints', 'Complaints', '☰'],
  ['cases', 'Cases', '▤'],
  ['domains', 'Domains', '◎'],
  ['graph', 'Graph', '✦'],
  ['notices', 'Notices', '✉'],
  ['monitoring', 'Monitoring', '◰'],
  ['settings', 'Settings', '⚙']
]

const CASE_ROUTES = ['inbox', 'complaints', 'cases', 'domains', 'graph', 'notices', 'monitoring']

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

function fmtStamp(value, upper) {
  if (!value) return ''
  const match = String(value).match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/)
  if (!match) return String(value)
  const month = MONTHS[Number(match[2]) - 1] || match[2]
  const stamp = `${Number(match[3])} ${month} ${match[1]}, ${match[4]}:${match[5]} IST`
  return upper ? stamp.toUpperCase() : stamp
}

function shortHash(value) {
  if (!value) return ''
  const text = String(value)
  return text.length > 10 ? `${text.slice(0, 4)}…${text.slice(-4)}` : text
}

function listOf(value) {
  return Array.isArray(value) ? value : []
}

// The API wraps each list in {count, <key>}; the demo fallbacks return a bare
// array. This reads either shape.
function rowsOf(payload, key) {
  if (Array.isArray(payload)) return payload
  if (payload && Array.isArray(payload[key])) return payload[key]
  return []
}

// ---------------------------------------------------------------- demo views
// Only used when the API cannot be reached, so a demo never shows a blank
// screen. Same fields the API returns, so one renderer serves both.

const demoCasesList = () => demoCases.map(c => ({
  id: c.id, shared_key: c.key, key_type: c.type, risk_level: c.level,
  complaint_count: c.complaints, indicator_count: c.indicators,
  distinct_indicator_count: c.indicators, last_complaint: c.last, note: c.note,
  opened_at: '', opened_by: 'not available', domains: c.domains || []
}))

const demoCaseDetail = id => {
  const all = demoCasesList()
  const found = all.find(c => c.id === id) || all[0]
  const members = demoComplaints
    .filter(c => (found.domains || []).includes(c.domain))
    .slice(0, found.complaint_count)
    .map(c => ({
      id: c.id, district: c.district, received_date: c.date, crime_info: c.text,
      indicator_count: c.indicators, status: c.status
    }))
  return { ...found, members }
}

const demoComplaintsList = () => demoComplaints.map(c => ({
  id: c.id, district: c.district, received_date: c.date, crime_info: c.text,
  indicator_count: c.indicators, status: c.status, domain: c.domain, category: c.category
}))

const demoComplaintDetail = id => {
  const all = demoComplaintsList()
  const found = all.find(c => c.id === id) || all[0]
  return {
    ...found,
    case_id: 'not available',
    indicators: [{ id: 1, type: 'Domain', normalised_value: found.domain }]
  }
}

const demoDomainsList = () => demoDomains.map(d => ({
  domain: d.domain, status: d.status, registered_on: d.reg, hosting: d.hosting,
  resolved_ip: d.ip, nameserver: d.ns, red_flag_count: d.firedCount,
  applicable_criteria: d.applicable, risk_percentage: d.pct, risk_level: d.risk,
  case_id: 'not available'
}))

const demoDomainDetail = name => {
  const d = demoDomains.find(x => x.domain === name) || demoDomains[0]
  const groups = [
    ['Domain & infrastructure', 'domain'],
    ['Website content', 'content'],
    ['Payment', 'payment'],
    ['Intelligence correlation', 'intel']
  ].map(([title, key]) => [title, d.flags.filter(f => f.cat === key).map(f => ({
    label: f.label, fired: f.fired, weight: f.weight, snippet: null, source: null
  }))])
  return {
    domain: d.domain, status: d.status, registered_on: d.reg, last_seen: '',
    case_id: 'not available',
    evidence: {
      requested_url: `http://${d.domain}/pay`, final_url: `https://${d.domain}/pay/step2`,
      http_status: 200, redirect_count: 1, page_title: 'Online Bill Payment',
      payment_page: 'yes', login_page: 'no', screenshot_sha256: ''
    },
    payModes: d.payModes,
    payment: {
      gateway: 'Not identified', beneficiary_visible: 'No', anonymous_transfer: 'Yes',
      suspicious_payment: 'Yes', unauthorised_gateway: 'Requires verification',
      action_recommended: 'Notice'
    },
    groups, firedCount: d.firedCount, applicable: d.applicable, pct: d.pct, risk: d.risk,
    classification: {
      primary: { id: null, category: 'Fake government website', confidence: 0.86 },
      alternatives: [{ id: null, category: 'Fake electricity bill payment', confidence: 0.72 }],
      status: 'not available'
    },
    verification: null, notice: null
  }
}

const demoGraph = () => {
  const nodes = []
  const edges = []
  const seen = new Set()
  const add = node => { if (!seen.has(node.id)) { seen.add(node.id); nodes.push(node) } }
  demoDomains.forEach(d => {
    add({ id: d.domain, label: d.domain, type: 'domain' })
    add({ id: d.ip, label: d.ip, type: 'ip' })
    edges.push({ source: d.domain, target: d.ip, type: 'shared_hosting' })
  })
  const counts = {
    domains: nodes.filter(n => n.type === 'domain').length,
    ips: nodes.filter(n => n.type === 'ip').length,
    payment_identifiers: 0,
    complaints: 0
  }
  return { nodes, edges, counts, cluster: null }
}

const demoNotices = () => demoDomains.map(d => {
  const verified = d.status === 'Previously Reported' || d.status === 'Blacklisted'
  const body = verified
    ? 'Draft notice under Section 79(3)(b), Information Technology Act\n\n'
      + `To the Designated Officer, ${d.domain}.\n\n`
      + 'This office has verified that the URL is being used to impersonate a government utility '
      + 'payment portal and to collect payments to a personal UPI identifier.\n\n'
      + 'You are requested to disable access to the said URL. Category: fake government website.'
    : ''
  return {
    id: d.domain, domain: d.domain,
    category: verified ? 'Fake government website' : 'not available',
    status: verified ? 'ready' : 'blocked',
    verified,
    evidence: { files: 4, hashes: 2, references: [] },
    body, created_at: '', generated_by: ''
  }
})

const demoMonitoring = () => demoDomains.slice(0, 5).map((d, i) => ({
  domain: d.domain, last_check: '2026-12-24 06:00', next_check: '2026-12-25 06:00',
  changed_fields: i === 0 ? ['Resolved IP', 'Certificate'] : i === 2 ? ['Payment identifier'] : [],
  alert: i === 0 || i === 2, checked_by: 'system'
}))

const demoAlerts = () => [
  {
    id: 1, domain: 'tneb-onlinebillpay.in', field: 'Resolved IP', was: '103.87.42.19',
    now: '185.42.9.77', at: '2026-12-24 06:00', acknowledged: false
  },
  {
    id: 2, domain: 'ebbill-tn-online.in', field: 'Payment identifier', was: 'tnebpay@ybl',
    now: 'ebpay@axl', at: '2026-12-24 06:00', acknowledged: false
  }
]

const demoSettings = () => ({
  demo_mode: true,
  banner: 'Decision-support only. AI outputs are recommendations and need human verification.',
  weights: { domain: 8, content: 5, payment: 7, intel: 6 },
  risk_bands: [
    { band: 'LOW', from: 0, to: 30 }, { band: 'MEDIUM', from: 30, to: 55 },
    { band: 'HIGH', from: 55, to: 80 }, { band: 'CRITICAL', from: 80, to: 100 }
  ],
  blacklist_sources: [
    { source: 'Internal NCRP history', type: 'Internal', last_synced: '2026-12-24 06:00' },
    { source: 'Cyber Crime Wing blocklist', type: 'Authorised', last_synced: '2026-12-24 06:00' },
    { source: 'Local threat feed (demo)', type: 'Authorised', last_synced: '2026-12-23 18:00' }
  ],
  model: { name: demoStats.model, reachable: false, status: 'not running · rules-based fallback active' },
  updated_at: null
})

const demoAudit = () => [
  ['2026-12-24 18:12', 'R. Priya', 'Opened case', 'CASE-2026-0142'],
  ['2026-12-24 18:14', 'R. Priya', 'Parsed file', 'ncrp_daily_2026-12-24.xlsx'],
  ['2026-12-24 18:42', 'system', 'Captured evidence', 'tneb-onlinebillpay.in'],
  ['2026-12-24 18:44', 'system', 'Scored domain', 'tneb-onlinebillpay.in · 70%'],
  ['2026-12-24 18:51', 'R. Priya', 'Verified classification', 'Fake government website'],
  ['2026-12-24 18:53', 'R. Priya', 'Generated notice', 'tneb-onlinebillpay.in'],
  ['2026-12-24 19:02', 'K. Anand', 'Edited weights', 'payment 7 → 8'],
  ['2026-12-24 19:03', 'K. Anand', 'Blocked action', 'attempted to open case · 403']
].map(([ts, actor, action, entity]) => ({ ts, actor, action, entity, role: '', detail: '', outcome: '' }))

// ---------------------------------------------------------------- API views

function viewDomainDetail(payload) {
  const groups = Object.entries(payload.red_flags || {}).map(([key, flags]) => [
    (payload.red_flag_categories || {})[key] || key,
    listOf(flags).map(f => ({
      label: f.label, fired: !!f.fired, weight: f.weight, snippet: f.snippet, source: f.source
    }))
  ])
  const entries = listOf(payload.payment_findings && payload.payment_findings.entries)
  const first = entries[0] || {}
  const suspicious = listOf(payload.red_flags && payload.red_flags.payment).some(f => f.fired)
  const totals = payload.red_flag_totals || {}
  const score = payload.score || null
  return {
    domain: payload.domain,
    status: payload.status,
    registered_on: payload.registered_on,
    last_seen: payload.last_seen,
    case_id: payload.case ? payload.case.id : 'not available',
    evidence: payload.evidence || null,
    payModes: listOf(payload.payment_findings && payload.payment_findings.modes),
    payment: {
      gateway: first.gateway, beneficiary_visible: first.beneficiary_visible,
      anonymous_transfer: first.anonymous_transfer,
      suspicious_payment: suspicious ? 'Yes' : 'No',
      unauthorised_gateway: first.unauthorised_gateway,
      action_recommended: first.action_recommended
    },
    groups,
    firedCount: totals.fired || 0,
    applicable: totals.applicable || 0,
    pct: score ? score.risk_percentage : 0,
    risk: score ? score.risk_level : 'not available',
    classification: payload.classification || { primary: null, alternatives: [], status: 'not available' },
    verification: payload.verification || null,
    notice: payload.notice || null
  }
}

// ---------------------------------------------------------------- loading

const NetContext = createContext(() => {})

function useLoad(loader, deps, fallback) {
  const net = useContext(NetContext)
  const netRef = useRef(net)
  netRef.current = net
  const [tick, setTick] = useState(0)
  const [state, setState] = useState({ data: null, loading: true, error: null })

  useEffect(() => {
    let alive = true
    setState({ data: null, loading: true, error: null })
    Promise.resolve()
      .then(loader)
      .then(
        data => {
          if (!alive) return
          netRef.current(false)
          setState({ data, loading: false, error: null })
        },
        error => {
          if (!alive) return
          if (error && error.name === 'NetworkError') {
            netRef.current(true)
            setState({
              data: typeof fallback === 'function' ? fallback() : fallback || null,
              loading: false, error: null
            })
            return
          }
          setState({
            data: null, loading: false,
            error: (error && error.message) || 'Something went wrong'
          })
        }
      )
    return () => { alive = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick])

  return { ...state, reload: () => setTick(t => t + 1) }
}

// ---------------------------------------------------------------- chrome

function Chip({ level }) {
  const l = (level || '').toLowerCase()
  return <span className={'chip ' + l}>{level}</span>
}

// The four risk bands, drawn as one filled chip and three muted outlines.
// The fill is set inline per band, because the chip classes alone leave the
// critical chip solid even when it is not the active one.
const RISK_BANDS_UI = [['LOW', 'Low'], ['MEDIUM', 'Medium'], ['HIGH', 'High'], ['CRITICAL', 'Critical']]

function bandStyle(band, active) {
  if (!active) {
    return {
      background: 'transparent',
      borderColor: 'var(--line)',
      color: 'var(--fg3)',
      opacity: 0.65
    }
  }
  const fill = band === 'LOW' ? 'var(--fg3)'
    : band === 'MEDIUM' ? 'var(--fg2)'
      : band === 'HIGH' ? 'var(--amber)'
        : 'var(--red-bg)'
  return { background: fill, borderColor: fill, color: 'var(--bg)', opacity: 1, fontWeight: 600 }
}

function BandStrip({ level }) {
  return (
    <div className="row-flex" style={{ gap: 6, marginTop: 6 }}>
      {RISK_BANDS_UI.map(([band, label]) => (
        <span key={band} className={'chip ' + band.toLowerCase()} style={bandStyle(band, level === band)}>
          {label}
        </span>
      ))}
    </div>
  )
}

function Loading({ label }) {
  return <div className="card"><div className="empty">Loading {label}…</div></div>
}

function LoadError({ label, message, onRetry }) {
  return (
    <div className="card">
      <div className="empty">
        Could not load {label}. {message}
        {onRetry && <div style={{ marginTop: 10 }}><button className="btn sm" onClick={onRetry}>Try again</button></div>}
      </div>
    </div>
  )
}

function Header({ user, theme, setTheme, onLogout, model }) {
  return (
    <div className="hdr">
      <div className="logo">CP</div>
      <div className="brand">Cyber Patrolling Workbench</div>
      <div className="sep" />
      <div className="sub">Cyber Crime Wing · Local instance</div>
      <div className="hdr-right">
        <span className="demo-chip">DEMO DATA</span>
        <span className="model"><i className="dot" /> Local model {model} · running</span>
        <span className="who">{user.name}</span>
        <span className="role-chip">{user.role}</span>
        <div className="theme-toggle">
          <button className={theme === 'light' ? 'on' : ''} onClick={() => setTheme('light')}>Light</button>
          <button className={theme === 'dark' ? 'on' : ''} onClick={() => setTheme('dark')}>Dark</button>
        </div>
        <button className="icon-btn" onClick={onLogout}>Sign out</button>
      </div>
    </div>
  )
}

function Login({ onLogin }) {
  const [email, setEmail] = useState('officer@demo.in')
  const [pw, setPw] = useState('demo1234')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setErr('')
    setBusy(true)
    try {
      const payload = await api.login(email.trim(), pw)
      onLogin({
        email: payload.user.email,
        name: payload.user.name,
        role: String(payload.user.role || '').toUpperCase()
      })
    } catch (error) {
      if (error && error.name === 'NetworkError') {
        const local = USERS.find(u => u.email === email.trim() && u.password === pw)
        if (local) { onLogin(local, { offline: true }); return }
        setErr('Backend not running, and those details do not match a demo account.')
      } else {
        setErr((error && error.message) || 'Sign-in failed.')
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login">
      <form className="login-card" onSubmit={submit}>
        <h2>Cyber Patrolling Workbench</h2>
        <p>Cyber Crime Wing · local instance</p>
        {err && <div className="err">{err}</div>}
        <div className="field">
          <label>Username</label>
          <input value={email} onChange={e => setEmail(e.target.value)} />
        </div>
        <div className="field">
          <label>Password</label>
          <input type="password" value={pw} onChange={e => setPw(e.target.value)} />
        </div>
        <button className="btn primary" style={{ width: '100%' }} disabled={busy}>
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
        <div className="hint">
          Officer: officer@demo.in / demo1234<br />
          Admin: admin@demo.in / demo1234
        </div>
      </form>
    </div>
  )
}

function PageHead({ title, sub, children }) {
  return (
    <div className="page-head">
      <div>
        <h1>{title}</h1>
        {sub && <p>{sub}</p>}
      </div>
      {children && <div className="actions">{children}</div>}
    </div>
  )
}

function StatusLine({ status }) {
  if (!status) return null
  return (
    <div className="card" style={{ marginTop: 0, marginBottom: 14 }}>
      <div style={{
        padding: '8px 14px', fontSize: 11.5,
        color: status.kind === 'err' ? 'var(--red)' : 'var(--green)'
      }}>{status.text}</div>
    </div>
  )
}

const MAPPING_FIELDS = [
  ['text_column', 'Complaint text', true],
  ['suspect_column', 'Suspect details', false],
  ['district_column', 'District', false],
  ['date_column', 'Received date', false]
]

function fileSize(bytes) {
  if (!bytes && bytes !== 0) return ''
  if (bytes < 1024) return `${bytes} B`
  return `${Math.round(bytes / 102.4) / 10} KB`
}

function Inbox() {
  const net = useContext(NetContext)
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [sheet, setSheet] = useState('')
  const [mapping, setMapping] = useState({ text_column: '', suspect_column: '', district_column: '', date_column: '' })
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState(null)
  const [result, setResult] = useState(null)
  const [dragging, setDragging] = useState(false)
  const input = useRef(null)

  function applyPreview(data) {
    setPreview(data)
    setSheet(data.sheet)
    setMapping({
      text_column: data.suggested.text_column || '',
      suspect_column: data.suggested.suspect_column || '',
      district_column: data.suggested.district_column || '',
      date_column: data.suggested.date_column || ''
    })
  }

  async function read(next, sheetName) {
    if (!next) return
    setFile(next)
    setResult(null)
    setStatus(null)
    setBusy(true)
    try {
      const data = await api.uploadPreview(next, sheetName ? { sheet: sheetName } : {})
      applyPreview(data)
      setStatus({
        kind: 'ok',
        text: `${data.file} read · ${data.row_count} data rows · ${data.kind.toUpperCase()}${data.sheets.length > 1 ? ` · ${data.sheets.length} sheets` : ''}. Pick the columns, then Upload.`
      })
    } catch (error) {
      if (error && error.name === 'NetworkError') net(true)
      setPreview(null)
      setStatus({ kind: 'err', text: (error && error.message) || 'That file could not be read.' })
    } finally {
      setBusy(false)
    }
  }

  function drop(event) {
    event.preventDefault()
    setDragging(false)
    const next = event.dataTransfer.files && event.dataTransfer.files[0]
    if (next) read(next)
  }

  async function upload() {
    if (!file || !mapping.text_column) return
    setBusy(true)
    setStatus(null)
    try {
      const saved = await api.uploadFile(file, { sheet, mapping })
      setResult(saved)
      setStatus({
        kind: 'ok',
        text: `Wrote ${saved.inserted} complaint${saved.inserted === 1 ? '' : 's'} from ${saved.file}` +
          `${saved.skipped ? ` · ${saved.skipped} row${saved.skipped === 1 ? '' : 's'} skipped` : ''} · ` +
          `${saved.indicator_count} indicators extracted. They are in Complaints now.`
      })
    } catch (error) {
      if (error && error.name === 'NetworkError') net(true)
      setStatus({ kind: 'err', text: (error && error.message) || 'The upload was not written.' })
    } finally {
      setBusy(false)
    }
  }

  const headers = preview ? preview.headers : []

  return (
    <>
      <PageHead title="Upload" sub="One complaint workbook for the day. The officer confirms which column is which before anything is written.">
        <button className="btn" onClick={() => input.current && input.current.click()} disabled={busy}>Choose file</button>
        <button className="btn primary" onClick={upload} disabled={busy || !file || !mapping.text_column}>
          {busy ? 'Working…' : 'Upload'}
        </button>
      </PageHead>
      <StatusLine status={status} />
      <input ref={input} type="file" accept=".csv,.xlsx" style={{ display: 'none' }}
        onChange={event => { const next = event.target.files && event.target.files[0]; event.target.value = ''; read(next) }} />

      <div className="card">
        <div className="card-head">SOURCE FILE<div className="right">{file ? file.name : 'no file chosen'}</div></div>
        <div style={{ padding: 14 }}>
          {!file && (
            <div className={'drop' + (dragging ? ' over' : '')}
              onDragOver={event => { event.preventDefault(); setDragging(true) }}
              onDragLeave={() => setDragging(false)}
              onDrop={drop}
              onClick={() => input.current && input.current.click()}>
              <strong>Drop a .csv or .xlsx here</strong>
              <div className="muted small" style={{ marginTop: 6 }}>or click to choose one. Nothing leaves this machine.</div>
            </div>
          )}
          {file && (
            <dl className="kv">
              <dt>File</dt><dd className="mono">{file.name}</dd>
              <dt>Size</dt><dd>{fileSize(file.size)}</dd>
              <dt>Detected type</dt>
              <dd>{preview ? `${preview.kind.toUpperCase()} · ${preview.sheets.length} sheet${preview.sheets.length === 1 ? '' : 's'} · ${preview.row_count} data rows` : 'reading…'}</dd>
              {preview && preview.sheets.length > 1 && (
                <>
                  <dt>Sheet</dt>
                  <dd>
                    <select style={{ width: 240 }} value={sheet} disabled={busy}
                      onChange={event => read(file, event.target.value)}>
                      {preview.sheets.map(name => <option key={name} value={name}>{name}</option>)}
                    </select>
                  </dd>
                </>
              )}
              <dt>SHA-256</dt><dd className="mono">{preview ? shortHash(preview.sha256) : 'not available'}</dd>
              <dt>Status</dt>
              <dd>{result ? <span className="chip green">Imported</span>
                : preview ? <span className="chip green">Read</span>
                  : <span className="chip">Awaiting parse</span>}</dd>
            </dl>
          )}
        </div>
      </div>

      {preview && (
        <div className="card">
          <div className="card-head">COLUMN MAPPING<div className="right">Complaint text is required</div></div>
          <div style={{ padding: 14, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            {MAPPING_FIELDS.map(([key, label, required]) => (
              <div className="field" key={key} style={{ marginBottom: 0 }}>
                <label>{label}{required ? ' · required' : ' · optional'}</label>
                <select value={mapping[key]} onChange={event => setMapping({ ...mapping, [key]: event.target.value })}>
                  <option value="">{required ? 'Pick a column…' : 'not in this file'}</option>
                  {headers.map(header => <option key={header} value={header}>{header}</option>)}
                </select>
              </div>
            ))}
          </div>
          <div style={{ padding: '0 14px 14px' }}>
            <div style={{ fontSize: 10, letterSpacing: '.07em', color: 'var(--fg3)', marginBottom: 6 }}>
              FIRST {Math.min(preview.preview.length, 8)} ROWS
            </div>
            <table>
              <thead><tr>{headers.map(header => <th key={header}>{header}</th>)}</tr></thead>
              <tbody>
                {preview.preview.map((line, index) => (
                  <tr key={index}>{line.map((cell, cellIndex) => (
                    <td key={cellIndex} className="dim" style={{ maxWidth: 260 }}>{cell || <span className="muted">empty</span>}</td>
                  ))}</tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {result && (
        <div className="card">
          <div className="card-head">IMPORT SUMMARY<div className="right">{result.source_file} · sheet {result.sheet}</div></div>
          <table>
            <thead><tr><th>Rows written</th><th>Skipped</th><th>Indicators extracted</th><th>Complaint ids</th></tr></thead>
            <tbody>
              <tr>
                <td>{result.inserted}</td>
                <td>{result.skipped}{listOf(result.skipped_rows).length ? ` · row ${listOf(result.skipped_rows)[0].row}: ${listOf(result.skipped_rows)[0].reason}` : ''}</td>
                <td>{result.indicator_count}</td>
                <td className="mono small">{listOf(result.ids).join(', ')}</td>
              </tr>
            </tbody>
          </table>
          {listOf(result.warnings).length > 0 && (
            <div style={{ padding: '8px 14px', color: 'var(--amber)', fontSize: 11 }}>{listOf(result.warnings).join(' · ')}</div>
          )}
        </div>
      )}
    </>
  )
}

function Complaints() {
  const list = useLoad(() => api.complaints(), [], demoComplaintsList)
  const [open, setOpen] = useState(null)
  const detail = useLoad(
    () => (open ? api.complaint(open) : Promise.resolve(null)),
    [open],
    () => (open ? demoComplaintDetail(open) : null)
  )
  const rows = rowsOf(list.data, 'complaints')
  const shown = rows.slice(0, 14)
  const c = detail.data

  return (
    <>
      <PageHead title="Complaints" sub="The day's complaints with the indicators pulled out of each one." />
      {list.loading && <Loading label="complaints" />}
      {list.error && <LoadError label="complaints" message={list.error} onRetry={list.reload} />}
      {!list.loading && !list.error && (
        <div className="card">
          <table>
            <thead><tr><th>Complaint</th><th>District</th><th>Received</th><th>Crime Additional Information</th><th>Indicators</th><th>Status</th></tr></thead>
            <tbody>
              {shown.map(x => (
                <tr key={x.id} onClick={() => setOpen(x.id)} style={open === x.id ? { background: 'var(--bg3)' } : {}}>
                  <td className="mono">{x.id}</td>
                  <td>{x.district}</td>
                  <td className="dim">{x.received_date}</td>
                  <td className="dim" style={{ maxWidth: 420 }}>{(x.crime_info || '').slice(0, 110)}…</td>
                  <td>{x.indicator_count}</td>
                  <td><span className="chip">{x.status}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
          <div style={{ padding: '8px 14px', color: 'var(--fg3)', fontSize: 11 }}>
            Showing {shown.length} of {rows.length}
          </div>
        </div>
      )}
      {open && detail.loading && <Loading label="the complaint" />}
      {open && detail.error && <LoadError label="the complaint" message={detail.error} onRetry={detail.reload} />}
      {c && !detail.loading && (
        <div className="card">
          <div className="card-head">{c.id}<div className="right">{c.district} · {c.received_date}</div></div>
          <div style={{ padding: 14 }}>
            <div className="dim" style={{ marginBottom: 10 }}>{c.crime_info}</div>
            <div className="pills">
              {listOf(c.indicators).map(i => (
                <span className="pill" key={i.id}>{i.normalised_value}</span>
              ))}
            </div>
          </div>
        </div>
      )}
    </>
  )
}

const KEY_TYPES = ['UPI ID', 'Domain', 'Resolved IP', 'Telegram', 'Phone', 'Nameserver', 'Complaint']
const RISK_LEVELS = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']

function Cases({ initialCase }) {
  const [version, setVersion] = useState(0)
  const [sel, setSel] = useState(initialCase || null)
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState(null)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({ shared_key: '', key_type: 'UPI ID', risk_level: 'HIGH', complaint_ids: '' })
  const [mergeId, setMergeId] = useState('')
  const [splitId, setSplitId] = useState('')

  const list = useLoad(() => api.cases(), [version], demoCasesList)
  const rows = rowsOf(list.data, 'cases')
  const active = sel || (rows[0] && rows[0].id) || null
  const detail = useLoad(
    () => (active ? api.case(active) : Promise.resolve(null)),
    [active, version],
    () => (active ? demoCaseDetail(active) : null)
  )
  const c = detail.data

  async function run(action, ok) {
    setBusy(true)
    setStatus(null)
    try {
      const result = await action()
      setStatus({ kind: 'ok', text: ok(result) })
      setVersion(v => v + 1)
      return result
    } catch (error) {
      setStatus({ kind: 'err', text: (error && error.message) || 'That did not work.' })
      return null
    } finally {
      setBusy(false)
    }
  }

  function create() {
    const ids = form.complaint_ids.split(',').map(s => s.trim()).filter(Boolean)
    return run(
      () => api.createCase({
        shared_key: form.shared_key.trim(),
        key_type: form.key_type,
        risk_level: form.risk_level,
        complaint_ids: ids
      }),
      created => {
        setShowForm(false)
        setForm({ shared_key: '', key_type: 'UPI ID', risk_level: 'HIGH', complaint_ids: '' })
        setSel(created.id)
        return `Opened ${created.id} with ${created.complaint_count} complaints.`
      }
    )
  }

  function merge() {
    return run(
      () => api.mergeCase(active, mergeId),
      result => {
        setMergeId('')
        return `${result.merged_case_id} merged into ${active}, ${result.moved} complaints moved.`
      }
    )
  }

  function split() {
    return run(
      () => api.splitCase(active, splitId),
      result => {
        setSplitId('')
        setSel(result.case.id)
        return `Moved ${result.case.members[0] ? result.case.members[0].id : 'the complaint'} into ${result.case.id}.`
      }
    )
  }

  async function exportCsv() {
    setBusy(true)
    setStatus(null)
    try {
      const file = await api.exportTable('cases', 'csv')
      setStatus({ kind: 'ok', text: `Downloaded ${file.name} (${Math.round(file.size / 102.4) / 10} KB).` })
    } catch (error) {
      setStatus({ kind: 'err', text: (error && error.message) || 'The export failed.' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHead title="Cases" sub="Complaints that share a payment identifier or the same infrastructure, grouped into one case.">
        <button className="btn" onClick={exportCsv} disabled={busy}>Export CSV</button>
        <button className="btn primary" onClick={() => setShowForm(v => !v)}>New case</button>
      </PageHead>
      <StatusLine status={status} />

      {showForm && (
        <div className="card">
          <div className="card-head">NEW CASE<div className="right">Officer only · audited</div></div>
          <div style={{ padding: 14, display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 12 }}>
            <div className="field" style={{ marginBottom: 0 }}>
              <label>Shared key</label>
              <input value={form.shared_key} placeholder="vidyasri.pay@okhdfcbank"
                onChange={e => setForm({ ...form, shared_key: e.target.value })} />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label>Key type</label>
              <select value={form.key_type} onChange={e => setForm({ ...form, key_type: e.target.value })}>
                {KEY_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label>Risk level</label>
              <select value={form.risk_level} onChange={e => setForm({ ...form, risk_level: e.target.value })}>
                {RISK_LEVELS.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div className="field" style={{ gridColumn: '1 / -1', marginBottom: 0 }}>
              <label>Complaint ids, comma separated (optional)</label>
              <input value={form.complaint_ids} placeholder="NCRP/2026/2412/88000, NCRP/2026/2412/88017"
                onChange={e => setForm({ ...form, complaint_ids: e.target.value })} />
            </div>
          </div>
          <div style={{ padding: '12px 14px', display: 'flex', gap: 8 }}>
            <button className="btn primary" onClick={create} disabled={busy || !form.shared_key.trim()}>
              {busy ? 'Creating…' : 'Create case'}
            </button>
            <button className="btn" onClick={() => setShowForm(false)}>Cancel</button>
          </div>
        </div>
      )}

      {list.loading && <Loading label="cases" />}
      {list.error && <LoadError label="cases" message={list.error} onRetry={list.reload} />}
      {!list.loading && !list.error && (
        <div className="card">
          <table>
            <thead><tr><th>Case</th><th>Shared key</th><th>Complaints</th><th>Combined indicators</th><th>Risk level</th><th>Last complaint</th></tr></thead>
            <tbody>
              {rows.map(x => (
                <tr key={x.id} onClick={() => setSel(x.id)} style={active === x.id ? { background: 'var(--bg3)' } : {}}>
                  <td className="mono">{x.id}</td>
                  <td><strong>{x.shared_key}</strong> <span className="muted">· {x.key_type}</span></td>
                  <td>{x.complaint_count}</td>
                  <td>{x.indicator_count}</td>
                  <td><Chip level={x.risk_level} /></td>
                  <td className="dim">{x.last_complaint || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {active && detail.loading && <Loading label="the case" />}
      {active && detail.error && <LoadError label="the case" message={detail.error} onRetry={detail.reload} />}
      {c && !detail.loading && (
        <div className="card">
          <div className="card-head">{c.id} · {c.complaint_count} COMPLAINTS GROUPED UNDER ONE {(c.key_type || '').toUpperCase()}
            <div className="right">Opened {fmtStamp(c.opened_at) || 'not available'}</div></div>
          <div style={{ padding: 14, display: 'flex', gap: 30, flexWrap: 'wrap' }}>
            <div>
              <div style={{ fontSize: 10, letterSpacing: '.07em', color: 'var(--fg3)' }}>SHARED KEY</div>
              <div style={{ fontWeight: 600, marginTop: 3 }}>{c.shared_key}</div>
              <div className="muted small">{c.key_type} · {c.note}</div>
            </div>
            <div>
              <div style={{ fontSize: 10, letterSpacing: '.07em', color: 'var(--fg3)' }}>COMBINED INDICATORS</div>
              <div style={{ marginTop: 3 }}>{c.indicator_count} indicators across {listOf(c.domains).length} domains</div>
            </div>
            <div>
              <div style={{ fontSize: 10, letterSpacing: '.07em', color: 'var(--fg3)' }}>RISK LEVEL</div>
              <div style={{ marginTop: 4 }}><Chip level={c.risk_level} /> <span className="muted small">AI recommendation</span></div>
            </div>
          </div>
          <div style={{ padding: '0 14px 14px', display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <span style={{ fontSize: 10, letterSpacing: '.07em', color: 'var(--fg3)' }}>MERGE / SPLIT</span>
            <select style={{ width: 210 }} value={mergeId} onChange={e => setMergeId(e.target.value)}>
              <option value="">Merge another case in…</option>
              {rows.filter(r => r.id !== c.id).map(r => (
                <option key={r.id} value={r.id}>{r.id} · {r.shared_key}</option>
              ))}
            </select>
            <button className="btn sm" onClick={merge} disabled={busy || !mergeId}>Merge</button>
            <select style={{ width: 240 }} value={splitId} onChange={e => setSplitId(e.target.value)}>
              <option value="">Split a complaint out…</option>
              {listOf(c.members).map(m => <option key={m.id} value={m.id}>{m.id}</option>)}
            </select>
            <button className="btn sm" onClick={split} disabled={busy || !splitId}>Split</button>
          </div>
          <table>
            <thead><tr><th>Complaint</th><th>District</th><th>Received</th><th>Crime Additional Information</th><th>Indicators</th><th>Status</th></tr></thead>
            <tbody>
              {listOf(c.members).map(x => (
                <tr key={x.id}>
                  <td className="mono">{x.id}</td><td>{x.district}</td><td className="dim">{x.received_date}</td>
                  <td className="dim" style={{ maxWidth: 360 }}>{(x.crime_info || '').slice(0, 95)}…</td>
                  <td>{x.indicator_count}</td><td><span className="chip">{x.status}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

function useExport(kind) {
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState(null)
  async function run(format = 'csv') {
    setBusy(true)
    setStatus(null)
    try {
      const file = await api.exportTable(kind, format)
      setStatus({
        kind: 'ok',
        text: `Downloaded ${file.name} (${Math.round(file.size / 102.4) / 10} KB).`
      })
    } catch (error) {
      setStatus({ kind: 'err', text: (error && error.message) || 'The export failed.' })
    } finally {
      setBusy(false)
    }
  }
  return { busy, status, run }
}

function Domains({ onOpen }) {
  const list = useLoad(() => api.domains(), [], demoDomainsList)
  const rows = rowsOf(list.data, 'domains')
  const exporter = useExport('domains')
  return (
    <>
      <PageHead title="Domains" sub="Every domain extracted from the complaints, with its label and current risk.">
        <button className="btn" onClick={() => exporter.run('csv')} disabled={exporter.busy}>Export CSV</button>
      </PageHead>
      <StatusLine status={exporter.status} />
      {list.loading && <Loading label="domains" />}
      {list.error && <LoadError label="domains" message={list.error} onRetry={list.reload} />}
      {!list.loading && !list.error && (
        <div className="card">
          <table>
            <thead><tr><th>Domain</th><th>Status label</th><th>Registered</th><th>Hosting</th><th>Risk</th><th>Red flags</th></tr></thead>
            <tbody>
              {rows.map(d => (
                <tr key={d.domain} onClick={() => onOpen(d.domain)}>
                  <td className="mono">{d.domain}</td>
                  <td><span className="chip">{d.status}</span></td>
                  <td className="dim">{d.registered_on}</td>
                  <td className="dim">{d.hosting}</td>
                  <td><Chip level={d.risk_level} /></td>
                  <td>{d.red_flag_count} of {d.applicable_criteria}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

function DomainDetail({ name, onBack }) {
  const [version, setVersion] = useState(0)
  const load = useLoad(
    () => api.domain(name).then(viewDomainDetail),
    [name, version],
    () => demoDomainDetail(name)
  )
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState(null)
  const [modifyOpen, setModifyOpen] = useState(false)
  const [modifyValue, setModifyValue] = useState('')

  const d = load.data
  if (load.loading) {
    return (
      <>
        <PageHead title={name}><button className="btn" onClick={onBack}>Back</button></PageHead>
        <Loading label="the domain" />
      </>
    )
  }
  if (load.error || !d) {
    return (
      <>
        <PageHead title={name}><button className="btn" onClick={onBack}>Back</button></PageHead>
        <LoadError label="the domain" message={load.error || 'No domain data.'} onRetry={load.reload} />
      </>
    )
  }

  const groups = d.groups || []
  const fired = groups.reduce((all, [, flags]) => all.concat(flags.filter(f => f.fired)), [])
  const ev = d.evidence || {}
  const pay = d.payment || {}
  const classification = d.classification || {}
  const primary = classification.primary || null
  const alternatives = listOf(classification.alternatives)
  const verified = d.verification

  async function decide(action, finalCategory) {
    setBusy(true)
    setStatus(null)
    try {
      const result = await api.verify({
        domain: d.domain,
        action,
        classification_id: primary && primary.id != null ? primary.id : undefined,
        final_category: finalCategory || undefined
      })
      const saved = result.verification
      setStatus({
        kind: 'ok',
        text: `Saved: ${saved.action.replace(/_/g, ' ')} · ${saved.final_category} by ${saved.verifier}.`
      })
      setModifyOpen(false)
      setVersion(v => v + 1)
    } catch (error) {
      setStatus({ kind: 'err', text: (error && error.message) || 'The verification was not saved.' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHead title={d.domain} sub={`First seen ${d.registered_on} · last seen ${d.last_seen} · ${d.case_id}`}>
        <button className="btn" onClick={onBack}>Back</button>
        <button className="btn primary" onClick={() => decide('accept')} disabled={busy}>
          {busy ? 'Saving…' : 'Verify classification'}
        </button>
      </PageHead>
      <StatusLine status={status} />
      <div className="two">
        <div>
          <div className="card">
            <div className="card-head">EVIDENCE CAPTURE · {fmtStamp(ev.accessed_at, true) || 'NOT AVAILABLE'}
              <div className="right">{ev.capture_method || 'GET and render only · no form filled, no payment made'}</div></div>
            <div style={{ padding: 14, display: 'grid', gridTemplateColumns: '190px 1fr', gap: 18 }}>
              <div style={{
                border: '1px solid var(--line)', borderRadius: 5, height: 130, background: 'var(--bg2)',
                display: 'grid', placeItems: 'center', color: 'var(--fg3)', fontSize: 11, textAlign: 'center', padding: 10
              }}>
                Screenshot<br />{d.domain}<br />
                <span className="mono" style={{ fontSize: 9 }}>sha256 {shortHash(ev.screenshot_sha256) || 'not available'}</span>
              </div>
              <dl className="kv">
                <dt>Requested URL</dt><dd className="mono">{ev.requested_url || 'not available'}</dd>
                <dt>Final URL</dt><dd className="mono">{ev.final_url || 'not available'}</dd>
                <dt>HTTP status</dt><dd>{ev.http_status || 'not available'} · {ev.redirect_count} redirect</dd>
                <dt>Page title</dt><dd>{ev.page_title || 'not available'}</dd>
                <dt>Payment page</dt><dd>{ev.payment_page || 'not available'}</dd>
                <dt>Login page</dt><dd>{ev.login_page || 'not available'}</dd>
              </dl>
            </div>
          </div>
          <div className="card">
            <div className="card-head">PAYMENT INTELLIGENCE · FROM PUBLIC PAGE CONTENT ONLY<div className="right">Passive inspection</div></div>
            <div style={{ padding: 14 }}>
              <div className="pills" style={{ marginBottom: 12 }}>
                {listOf(d.payModes).map(m => <span key={m} className="pill">{m}</span>)}
              </div>
              <dl className="kv">
                <dt>Gateway</dt><dd>{pay.gateway || 'not available'}</dd>
                <dt>Beneficiary visible</dt><dd>{pay.beneficiary_visible || 'not available'}</dd>
                <dt>Anonymous payment</dt><dd>{pay.anonymous_transfer || 'not available'}</dd>
                <dt>Suspicious payment</dt><dd>{pay.suspicious_payment || 'not available'}</dd>
                <dt>Unauthorised gateway</dt><dd>{pay.unauthorised_gateway || 'not available'}</dd>
                <dt>Action recommended</dt><dd>{pay.action_recommended || 'not available'}</dd>
              </dl>
            </div>
          </div>
          <div className="card">
            <div className="card-head">RED FLAGS · {d.firedCount} FIRED OF {d.applicable} APPLICABLE<div className="right">Weights editable in Settings</div></div>
            <div style={{ padding: '6px 14px 14px' }}>
              {groups.map(([title, flags]) => (
                <div key={title} style={{ marginTop: 10 }}>
                  <div style={{ fontSize: 10, letterSpacing: '.07em', color: 'var(--fg3)', marginBottom: 4 }}>{title.toUpperCase()}</div>
                  {flags.map(f => (
                    <div key={f.label} className={'flag' + (f.fired ? ' on' : '')}>
                      <span className="box">{f.fired ? '✓' : ''}</span>
                      <span style={{ opacity: f.fired ? 1 : 0.55 }}>{f.label}</span>
                      <span className="w">weight {f.weight}</span>
                    </div>
                  ))}
                </div>
              ))}
            </div>
          </div>
        </div>
        <div>
          <div className="card" style={{ position: 'sticky', top: 0 }}>
            <div className="card-head">WHY THIS SCORE<div className="right">AI recommendation</div></div>
            <div style={{ padding: 14 }}>
              <div className="stat">{d.pct}%</div>
              <div className="bar"><span style={{ width: d.pct + '%' }} /></div>
              <BandStrip level={d.risk} />
              <dl className="kv" style={{ marginTop: 14 }}>
                <dt>Red flags fired</dt><dd>{d.firedCount}</dd>
                <dt>Applicable criteria</dt><dd>{d.applicable}</dd>
                <dt>Risk level</dt><dd><Chip level={d.risk} /></dd>
              </dl>
              <div style={{ marginTop: 14, borderTop: '1px solid var(--line)', paddingTop: 10 }}>
                {fired.slice(0, 6).map(f => (
                  <div className="flag" key={f.label}>
                    <span className="box" style={{ background: 'var(--fg)', borderColor: 'var(--fg)', color: 'var(--bg)' }}>✓</span>
                    <span>{f.label}<div className="flag-note">{f.snippet || 'seen on the captured page'}</div></span>
                    <span className="w">+{f.weight}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
          <div className="card">
            <div className="card-head">CLASSIFICATION<div className="right">{classification.status && classification.status !== 'not available' ? classification.status : 'awaiting verification'}</div></div>
            <div style={{ padding: 14 }}>
              {primary ? (
                <div>{primary.category} <span className="muted small">· confidence {primary.confidence}</span></div>
              ) : (
                <div className="muted">No classification on file.</div>
              )}
              {alternatives.map(a => (
                <div key={a.id || a.category} style={{ marginTop: 4 }}>
                  {a.category} <span className="muted small">· confidence {a.confidence}</span>
                </div>
              ))}
              <div className="row-flex" style={{ marginTop: 12, gap: 8 }}>
                <button className="btn sm" onClick={() => decide('accept')} disabled={busy || !primary}>Accept</button>
                <button className="btn sm" onClick={() => { setModifyOpen(v => !v); setModifyValue(primary ? primary.category : '') }} disabled={busy || !primary}>Modify</button>
                <button className="btn sm" onClick={() => decide('reject')} disabled={busy || !primary}>Reject</button>
              </div>
              {modifyOpen && (
                <div style={{ marginTop: 10 }}>
                  <label>Final category</label>
                  <input value={modifyValue} onChange={e => setModifyValue(e.target.value)} placeholder="Fake electricity bill payment" />
                  <button className="btn sm" style={{ marginTop: 8 }} onClick={() => decide('modify', modifyValue.trim())}
                    disabled={busy || !modifyValue.trim()}>Save category</button>
                </div>
              )}
              {verified && (
                <div className="kv" style={{ marginTop: 12 }}>
                  <dt>Verified as</dt><dd>{verified.final_category}</dd>
                  <dt>By</dt><dd>{verified.verifier} · {fmtStamp(verified.verified_at)}</dd>
                </div>
              )}
              <div className="hint" style={{ borderTop: '1px solid var(--line)' }}>
                Category is final only after human verification, and a notice cannot be generated before that.
              </div>
            </div>
          </div>
        </div>
      </div>
    </>
  )
}

const GRAPH_COLUMNS = { complaint: 0, domain: 1, payment: 2, ip: 3 }
const GRAPH_X = [70, 230, 390, 540]

function layoutGraph(nodes, edges) {
  const groups = [[], [], [], []]
  nodes.forEach(node => {
    const column = GRAPH_COLUMNS[node.type] == null ? 1 : GRAPH_COLUMNS[node.type]
    groups[column].push(node)
  })
  const tallest = Math.max(...groups.map(group => group.length), 1)
  const height = Math.max(400, 60 + (tallest - 1) * 46)
  const placed = {}
  groups.forEach((group, column) => {
    const step = group.length > 1 ? (height - 100) / (group.length - 1) : 0
    group.forEach((node, index) => {
      placed[node.id] = {
        x: GRAPH_X[column],
        y: group.length > 1 ? 50 + index * step : height / 2
      }
    })
  })
  const lines = edges
    .map(edge => [placed[edge.source], placed[edge.target], edge])
    .filter(([from, to]) => from && to)
  return { placed, lines, height }
}

const GRAPH_FILTERS = [
  ['domain', 'Domains'],
  ['ip', 'IPs'],
  ['payment', 'Payment identifiers'],
  ['complaint', 'Complaints']
]

function Graph({ onOpenCase }) {
  const load = useLoad(() => api.graph(), [], demoGraph)
  const data = load.data
  const nodes = listOf(data && data.nodes)
  const edges = listOf(data && data.edges)
  const counts = (data && data.counts) || {}
  const cluster = data && data.cluster
  const [hidden, setHidden] = useState(() => new Set())
  const [selected, setSelected] = useState(null)

  const shown = nodes.filter(node => !hidden.has(node.type))
  const shownIds = new Set(shown.map(node => node.id))
  const shownEdges = edges.filter(edge => shownIds.has(edge.source) && shownIds.has(edge.target))
  const { placed, lines, height } = useMemo(() => layoutGraph(shown, shownEdges), [data, hidden])

  function toggle(type) {
    setHidden(current => {
      const next = new Set(current)
      if (next.has(type)) next.delete(type)
      else next.add(type)
      return next
    })
  }

  if (load.loading) {
    return (
      <>
        <PageHead title="Graph" />
        <Loading label="the graph" />
      </>
    )
  }
  if (load.error) {
    return (
      <>
        <PageHead title="Graph" />
        <LoadError label="the graph" message={load.error} onRetry={load.reload} />
      </>
    )
  }

  const colour = type => type === 'domain' ? 'var(--fg)' : type === 'ip' ? 'var(--fg2)'
    : type === 'payment' ? 'var(--amber)' : 'var(--fg3)'
  const typeOf = {}
  nodes.forEach(node => { typeOf[node.id] = node.type })
  const identifierType = {}
  nodes.forEach(node => { identifierType[node.id] = node.identifier_type || '' })
  const byId = {}
  nodes.forEach(node => { byId[node.id] = node })

  const clusterDomains = cluster ? listOf(cluster.domains) : []
  const linkedComplaints = cluster
    ? edges.filter(e => e.type === 'reported_on' && clusterDomains.includes(e.target)).map(e => e.source)
    : []
  const memberRows = cluster ? Array.from(new Set([...listOf(cluster.members), ...linkedComplaints])) : []

  function labelFor(id) {
    const type = typeOf[id]
    if (type === 'domain') return 'domain'
    if (type === 'ip') return 'IP'
    if (type === 'payment') return identifierType[id] || 'UPI ID'
    return 'complaint'
  }

  const selectedNode = selected ? byId[selected] : null
  const neighbours = selected
    ? Array.from(new Set(edges
      .filter(edge => edge.source === selected || edge.target === selected)
      .map(edge => (edge.source === selected ? edge.target : edge.source))))
    : []

  const details = []
  if (selectedNode) {
    details.push(['Node', selectedNode.type])
    if (selectedNode.type === 'domain') details.push(['Risk', selectedNode.status_risk || 'not available'])
    if (selectedNode.type === 'ip') details.push(['Hosting', selectedNode.hosting || 'not available'])
    if (selectedNode.type === 'payment') details.push(['Identifier type', selectedNode.identifier_type || 'not available'])
    if (selectedNode.type === 'complaint') details.push(['Received', selectedNode.received_date || 'not available'])
    details.push(['Connections', neighbours.length])
  }

  return (
    <>
      <PageHead title="Graph" sub="Domains, IPs, payment identifiers and complaints, linked by shared hosting, nameserver, redirect and payment use.">
        {GRAPH_FILTERS.map(([type, label]) => (
          <button key={type} className={'btn filter' + (hidden.has(type) ? ' off' : '')}
            aria-pressed={!hidden.has(type)}
            title={hidden.has(type) ? `Show ${label.toLowerCase()}` : `Hide ${label.toLowerCase()}`}
            onClick={() => toggle(type)}>
            {label} {counts[type === 'payment' ? 'payment_identifiers' : type === 'domain' ? 'domains' : type === 'ip' ? 'ips' : 'complaints'] || 0}
          </button>
        ))}
      </PageHead>
      <div className="two">
        <div className="graph-wrap">
          {shown.length === 0 && <div className="empty">Every node type is filtered out. Turn one back on.</div>}
          {shown.length > 0 && (
            <svg viewBox={`0 0 620 ${height}`} style={{ width: '100%', height: Math.max(420, height), display: 'block' }}>
              {lines.map(([from, to, edge], index) => (
                <line key={index} x1={from.x} y1={from.y} x2={to.x} y2={to.y}
                  stroke={selected && (edge.source === selected || edge.target === selected) ? 'var(--fg2)' : 'var(--line)'}
                  strokeWidth={selected && (edge.source === selected || edge.target === selected) ? 2 : 1.4} />
              ))}
              {shown.map(node => (
                <g key={node.id} onClick={() => setSelected(node.id)} style={{ cursor: 'pointer' }}>
                  <circle cx={placed[node.id].x} cy={placed[node.id].y} r={16} fill="transparent" />
                  {selected === node.id && (
                    <circle cx={placed[node.id].x} cy={placed[node.id].y} r={13}
                      fill="none" stroke="var(--fg)" strokeWidth="1" strokeDasharray="2 2" />
                  )}
                  <circle cx={placed[node.id].x} cy={placed[node.id].y} r={node.type === 'complaint' ? 6 : 8}
                    fill={node.type === 'complaint' ? colour(node.type) : 'var(--bg)'}
                    stroke={colour(node.type)} strokeWidth={selected === node.id ? 3 : 1.6} />
                  <text x={placed[node.id].x} y={placed[node.id].y - 14} fontSize="9.5" textAnchor="middle"
                    fill={selected === node.id ? 'var(--fg)' : 'var(--fg2)'}
                    fontWeight={selected === node.id ? 600 : 400}>{node.label}</text>
                </g>
              ))}
            </svg>
          )}
          <div className="legend">
            <span><i style={{ background: 'var(--fg)' }} />Domain</span>
            <span><i style={{ background: 'var(--fg2)' }} />IP</span>
            <span><i style={{ background: 'var(--amber)' }} />Payment identifier</span>
            <span><i style={{ background: 'var(--fg3)' }} />Complaint</span>
            <span style={{ marginLeft: 'auto' }}>{shown.length} of {nodes.length} nodes shown · click a node for its details</span>
          </div>
        </div>
        <div>
          <div className="card">
            <div className="card-head">SELECTED NODE<div className="right">{selectedNode ? labelFor(selectedNode.id) : 'nothing selected'}</div></div>
            {selectedNode ? (
              <div style={{ padding: 14 }}>
                <div className="mono" style={{ fontSize: 12.5, wordBreak: 'break-all' }}>{selectedNode.label}</div>
                <div className="row-flex" style={{ marginTop: 8, gap: 6 }}>
                  <span className="chip">{labelFor(selectedNode.id)}</span>
                  {selectedNode.status_risk && <Chip level={selectedNode.status_risk} />}
                </div>
                <dl className="kv" style={{ marginTop: 12 }}>
                  {details.map(([key, value]) => <React.Fragment key={key}><dt>{key}</dt><dd>{value}</dd></React.Fragment>)}
                </dl>
                {neighbours.length > 0 && (
                  <>
                    <div style={{ fontSize: 10, letterSpacing: '.07em', color: 'var(--fg3)', margin: '14px 0 6px' }}>
                      LINKED NODES
                    </div>
                    <div className="pills">
                      {neighbours.map(id => (
                        <button key={id} className="pill" onClick={() => setSelected(id)}>{id}</button>
                      ))}
                    </div>
                  </>
                )}
              </div>
            ) : (
              <div className="empty">Click a node in the graph to see what it is and what it is linked to.</div>
            )}
          </div>
          <div className="card">
            <div className="card-head">CLUSTER {cluster ? cluster.id : ''}<div className="right">AI recommendation</div></div>
            <div style={{ padding: 14 }}>
              {cluster ? (
                <>
                  <div className="row-flex"><Chip level={cluster.risk_level} /><span className="muted small">risk {cluster.risk_percentage}%</span></div>
                  <dl className="kv" style={{ marginTop: 12 }}>
                    <dt>Domains</dt><dd>{clusterDomains.length}</dd>
                    <dt>IP addresses</dt><dd>{cluster.ip ? `1 · ${cluster.ip}` : 'not available'}</dd>
                    <dt>Nameserver</dt><dd>{cluster.nameserver || 'not available'}</dd>
                    <dt>Payment identifiers</dt><dd>{listOf(cluster.payment_identifiers).length} UPI IDs</dd>
                    <dt>Complaints</dt><dd>{linkedComplaints.length}</dd>
                    <dt>Case</dt><dd className="mono">{cluster.case_id || 'not available'}</dd>
                  </dl>
                  <button className="btn primary" style={{ width: '100%', marginTop: 12 }}
                    disabled={!cluster.case_id || !onOpenCase}
                    onClick={() => onOpenCase && onOpenCase(cluster.case_id)}>
                    Open case
                  </button>
                </>
              ) : <div className="muted small">No cluster in this dataset.</div>}
            </div>
          </div>
          <div className="card">
            <div className="card-head">MEMBERS<div className="right">by node</div></div>
            <table>
              <tbody>
                {memberRows.map(id => (
                  <tr key={id} onClick={() => setSelected(id)}>
                    <td className="mono small">{id}</td>
                    <td className="muted small" style={{ textAlign: 'right' }}>{labelFor(id)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </>
  )
}

function Notices() {
  const [version, setVersion] = useState(0)
  const list = useLoad(() => api.notices(), [version], demoNotices)
  const [selected, setSelected] = useState(null)
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState(null)
  const rows = rowsOf(list.data, 'notices')
  const current = rows.find(n => n.domain === selected)
    || rows.find(n => n.status === 'ready')
    || rows[0]
    || null

  // Generate writes the .docx and the .pdf on the server, then the browser
  // saves the format that was asked for. A blocked domain comes back as a 409
  // with the reason, and that reason is what the officer sees.
  async function deliver(notice, format) {
    setBusy(true)
    setStatus(null)
    try {
      const result = await api.generateNotice(notice.domain)
      const file = await api.downloadNotice(notice.domain, format)
      setStatus({
        kind: 'ok',
        text: `Downloaded ${file.name} (${fileSize(file.size)}) for ${notice.domain} · ${result.category} · ${fmtStamp(result.created_at)}.`
      })
      setSelected(notice.domain)
      setVersion(v => v + 1)
    } catch (error) {
      const blocked = error && error.status === 409
      setStatus({
        kind: 'err',
        text: (blocked ? 'Blocked: ' : '') + ((error && error.message) || 'The notice was not generated.')
      })
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHead title="Notices" sub="Section 79(3)(b) drafts, generated only from a verified category and its evidence pack." />
      <StatusLine status={status} />
      {list.loading && <Loading label="notices" />}
      {list.error && <LoadError label="notices" message={list.error} onRetry={list.reload} />}
      {!list.loading && !list.error && (
        <div className="card">
          <table>
            <thead><tr><th>Domain</th><th>Verified category</th><th>Evidence</th><th>Files</th><th>Status</th><th></th></tr></thead>
            <tbody>
              {rows.map(n => {
                const ready = n.status === 'ready'
                return (
                  <tr key={n.domain} style={current && current.domain === n.domain ? { background: 'var(--bg3)' } : {}}>
                    <td className="mono">{n.domain}</td>
                    <td>{n.category && n.category !== 'not available' ? n.category
  : n.verified ? n.verified_category
  : <span className="muted">Not verified</span>}</td>
                    <td>{n.evidence ? `${n.evidence.files} files · ${n.evidence.hashes} hashes` : '—'}</td>
                    <td className="small">
                      {n.files && (n.files.docx || n.files.pdf) ? (
                        <>
                          {n.files.docx ? <span className="chip green">DOCX</span> : <span className="muted">docx —</span>}{' '}
                          {n.files.pdf ? <span className="chip green">PDF</span> : <span className="muted">pdf —</span>}
                        </>
                      ) : <span className="muted">not written</span>}
                    </td>
                    <td>{ready ? <span className="chip green">Ready</span>
                      : n.verified ? <span className="chip">Verified</span>
                      : <span className="chip">Blocked</span>}</td>
                    <td style={{ textAlign: 'right' }}>
                      <button className="btn sm" onClick={() => setSelected(n.domain)} disabled={!ready}>Preview</button>{' '}
                      <button className="btn sm" onClick={() => deliver(n, 'docx')} disabled={busy}>DOCX</button>{' '}
                      <button className="btn sm" onClick={() => deliver(n, 'pdf')} disabled={busy}>PDF</button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {current && (
        <div className="card">
          <div className="card-head">PREVIEW · {current.domain}<div className="right">{current.status}</div></div>
          <div style={{ padding: 18, fontSize: 12.5, lineHeight: 1.7 }}>
            {(current.body && current.body !== 'not available' ? current.body : 'No draft yet. Generate one after the category is verified.')
              .split('\n\n')
              .filter(Boolean)
              .map((paragraph, index) => (
                <div key={index} className={index === 0 ? '' : 'dim'}
                  style={index === 0 ? { fontWeight: 600, marginBottom: 8 } : { marginBottom: 8 }}>
                  {paragraph}
                </div>
              ))}
          </div>
        </div>
      )}
    </>
  )
}

function Monitoring() {
  const [version, setVersion] = useState(0)
  const runs = useLoad(() => api.monitoring(), [version], demoMonitoring)
  const changes = useLoad(() => api.alerts(), [version], demoAlerts)
  const exporter = useExport('alerts')
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState(null)
  const [batch, setBatch] = useState(null)
  const runRows = rowsOf(runs.data, 'runs')
  const alertRows = rowsOf(changes.data, 'alerts')
  const watched = listOf(runs.data && runs.data.watched_fields)

  function report(result, label) {
    const changed = listOf(result.changed_fields)
    setBatch(result)
    setStatus({
      kind: 'ok',
      text: changed.length
        ? `${label}: ${changed.join(', ')} changed · ${result.alerts_created} alert${result.alerts_created === 1 ? '' : 's'} raised at ${result.checked_at}.`
        : `${label}: no change since the last check at ${result.checked_at}.`
    })
    setVersion(v => v + 1)
  }

  async function recheckAll() {
    setBusy(true)
    setStatus(null)
    try {
      const result = await api.recheckAll()
      setBatch(result)
      setStatus({
        kind: 'ok',
        text: `${result.domains} domains re-checked · ${result.changed_domains} changed · ${result.alerts_created} alerts raised.`
      })
      setVersion(v => v + 1)
    } catch (error) {
      setStatus({ kind: 'err', text: (error && error.message) || 'The re-check did not run.' })
    } finally {
      setBusy(false)
    }
  }

  async function recheckOne(domain) {
    setBusy(true)
    setStatus(null)
    try {
      report(await api.recheck(domain), domain)
    } catch (error) {
      setStatus({ kind: 'err', text: (error && error.message) || 'The re-check did not run.' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHead title="Monitoring" sub="Watched domains, with the last check, the next check and what changed.">
        <button className="btn" onClick={() => exporter.run('csv')} disabled={exporter.busy}>Export CSV</button>
        <button className="btn primary" onClick={recheckAll} disabled={busy}>
          {busy ? 'Re-checking…' : 'Re-check all'}
        </button>
      </PageHead>
      <StatusLine status={status} />
      {batch && batch.changes && (
        <div className="card">
          <div className="card-head">THIS RE-CHECK · {batch.domain}<div className="right">{batch.checked_at}</div></div>
          <table>
            <thead><tr><th>Field</th><th>Was</th><th>Now</th></tr></thead>
            <tbody>
              {listOf(batch.changes).map(change => (
                <tr key={change.field}>
                  <td>{change.field}</td>
                  <td className="mono dim" style={{ maxWidth: 230, wordBreak: 'break-all' }}>{change.was}</td>
                  <td className="mono" style={{ maxWidth: 230, wordBreak: 'break-all' }}>{change.now}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {(runs.loading || changes.loading) && <Loading label="monitoring" />}
      {(runs.error || changes.error) && (
        <LoadError label="monitoring" message={runs.error || changes.error}
          onRetry={() => { runs.reload(); changes.reload() }} />
      )}
      {!runs.loading && !changes.loading && !runs.error && !changes.error && (
        <>
          <div className="card">
            <div className="card-head">WATCHLIST<div className="right">{watched.length || 8} fields watched · IP, DNS, nameservers, registrar, certificate, content hash, gateway, payment identifiers</div></div>
            <table>
              <thead><tr><th>Domain</th><th>Last check</th><th>Next check</th><th>Changed fields</th><th>Alert</th><th>Checked by</th><th></th></tr></thead>
              <tbody>
                {runRows.map((run, index) => (
                  <tr key={run.domain + run.last_check + index}>
                    <td className="mono">{run.domain}</td>
                    <td className="dim">{run.last_check}</td>
                    <td className="dim">{run.next_check}</td>
                    <td>{listOf(run.changed_fields).length
                      ? listOf(run.changed_fields).join(', ')
                      : <span className="muted">none</span>}</td>
                    <td>{run.alert ? <span className="chip high">Alert</span> : <span className="muted">—</span>}</td>
                    <td className="dim small">{run.checked_by}</td>
                    <td style={{ textAlign: 'right' }}>
                      <button className="btn sm" onClick={() => recheckOne(run.domain)} disabled={busy}>Re-check</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="card">
            <div className="card-head">ALERTS<div className="right">{alertRows.length} raised · one per changed field</div></div>
            <table>
              <thead><tr><th>Domain</th><th>Field</th><th>Was</th><th>Now</th><th>At</th></tr></thead>
              <tbody>
                {alertRows.map(alert => (
                  <tr key={alert.id}>
                    <td className="mono">{alert.domain}</td><td>{alert.field}</td>
                    <td className="mono dim" style={{ maxWidth: 220, wordBreak: 'break-all' }}>{alert.was}</td>
                    <td className="mono" style={{ maxWidth: 220, wordBreak: 'break-all' }}>{alert.now}</td>
                    <td className="dim" style={{ whiteSpace: 'nowrap' }}>{fmtStamp(alert.at) || alert.at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  )
}

const CATEGORY_TITLES = {
  domain: 'Domain & infrastructure',
  content: 'Website content',
  payment: 'Payment',
  intel: 'Intelligence correlation'
}

function Settings({ role }) {
  const isAdmin = role === 'ADMIN'
  const load = useLoad(
    () => (isAdmin ? api.settings() : Promise.resolve(null)),
    [isAdmin],
    () => (isAdmin ? demoSettings() : null)
  )
  const [weights, setWeights] = useState(null)
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState(null)
  const data = load.data

  useEffect(() => {
    if (data && data.weights) setWeights({ ...data.weights })
  }, [data])

  if (!isAdmin) {
    return (
      <>
        <PageHead title="Settings" sub="Admin only." />
        <div className="card"><div className="empty">The officer account cannot open Settings. This is enforced in the backend.</div></div>
      </>
    )
  }

  async function save() {
    setBusy(true)
    setStatus(null)
    try {
      const result = await api.saveSettings({ weights })
      setStatus({
        kind: 'ok',
        text: `Saved ${result.changed.join(', ')} · ${result.scores.domains_scored} domain scores recomputed.`
      })
      load.reload()
    } catch (error) {
      setStatus({ kind: 'err', text: (error && error.message) || 'Settings were not saved.' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHead title="Settings" sub="Weights, risk bands and sources. Everything here is data, not code.">
        <button className="btn primary" onClick={save} disabled={busy || !weights}>
          {busy ? 'Saving…' : 'Save'}
        </button>
      </PageHead>
      <StatusLine status={status} />
      {load.loading && <Loading label="settings" />}
      {load.error && <LoadError label="settings" message={load.error} onRetry={load.reload} />}
      {data && !load.loading && (
        <>
          <div className="card">
            <div className="card-head">FLAG WEIGHTS<div className="right">1 to 20 · admin only</div></div>
            <table>
              <thead><tr><th>Category</th><th>Default weight</th><th>Editable</th></tr></thead>
              <tbody>
                {Object.keys(CATEGORY_TITLES).map(key => (
                  <tr key={key}>
                    <td>{CATEGORY_TITLES[key]}</td>
                    <td>
                      <input type="number" min="1" max="20" style={{ width: 80 }}
                        value={weights && weights[key] != null ? weights[key] : ''}
                        onChange={e => setWeights({ ...(weights || {}), [key]: Number(e.target.value) })} />
                    </td>
                    <td>yes</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="card">
            <div className="card-head">RISK BANDS</div>
            <table>
              <thead><tr><th>Band</th><th>From</th><th>To</th></tr></thead>
              <tbody>
                {listOf(data.risk_bands).map(band => (
                  <tr key={band.band}>
                    <td><span className={'chip ' + band.band.toLowerCase()}>{band.band.charAt(0) + band.band.slice(1).toLowerCase()}</span></td>
                    <td>{band.from}</td><td>{band.to}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="card">
            <div className="card-head">BLACKLIST SOURCES</div>
            <table>
              <thead><tr><th>Source</th><th>Type</th><th>Last synced</th></tr></thead>
              <tbody>
                {listOf(data.blacklist_sources).map(source => (
                  <tr key={source.source}>
                    <td>{source.source}</td><td>{source.type || 'not available'}</td>
                    <td className="dim">{source.last_synced || 'not available'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  )
}

function Audit() {
  const load = useLoad(() => api.audit({ limit: 200 }), [], demoAudit)
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState(null)
  const rows = rowsOf(load.data, 'audit')

  async function exportCsv() {
    setBusy(true)
    setStatus(null)
    try {
      const file = await api.exportAudit()
      setStatus({ kind: 'ok', text: `Downloaded ${file.name} (${Math.round(file.size / 102.4) / 10} KB).` })
    } catch (error) {
      setStatus({ kind: 'err', text: (error && error.message) || 'The export failed.' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <PageHead title="Audit log" sub="Append only. No role can edit or delete an entry.">
        <button className="btn" onClick={exportCsv} disabled={busy}>Export CSV</button>
      </PageHead>
      <StatusLine status={status} />
      {load.loading && <Loading label="the audit log" />}
      {load.error && <LoadError label="the audit log" message={load.error} onRetry={load.reload} />}
      {!load.loading && !load.error && (
        <div className="card">
          <table>
            <thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Entity</th></tr></thead>
            <tbody>
              {rows.map((entry, index) => (
                <tr key={entry.id || index}>
                  <td className="dim">{entry.ts}</td>
                  <td>{entry.actor}</td>
                  <td>{entry.action}</td>
                  <td className="mono small">{entry.entity}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

export default function App() {
  const [user, setUser] = useState(null)
  const [route, setRoute] = useState('cases')
  const [domain, setDomain] = useState(null)
  const [caseId, setCaseId] = useState(null)
  const [theme, setTheme] = useState(() => localStorage.getItem('cpw-theme') || 'light')
  const [offline, setOffline] = useState(false)
  const [blocked403, setBlocked403] = useState(false)
  const [model, setModel] = useState(demoStats.model)

  useEffect(() => {
    localStorage.setItem('cpw-theme', theme)
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  useEffect(() => {
    api.setUnauthorizedHandler(() => { setUser(null); setDomain(null) })
    api.setForbiddenHandler(() => setBlocked403(true))
  }, [])

  useEffect(() => {
    if (!user) return
    api.settings()
      .then(payload => { if (payload && payload.model && payload.model.name) setModel(payload.model.name) })
      .catch(() => {})
  }, [user])

  if (!user) {
    return (
      <div data-theme={theme} style={{ height: '100%' }}>
        <Login onLogin={(u, options) => {
          setUser(u)
          setRoute(u.role === 'ADMIN' ? 'settings' : 'cases')
          setBlocked403(false)
          setOffline(!!(options && options.offline))
        }} />
      </div>
    )
  }

  const admin = user.role === 'ADMIN'
  const blocked = blocked403 || (admin && CASE_ROUTES.includes(route))

  let body
  if (blocked) {
    body = (
      <>
        <PageHead title="Not available to this role" sub="The administrator cannot open case data. This is enforced in the backend." />
        <div className="card"><div className="empty">403 · blocked for the {admin ? 'admin' : 'current'} role</div></div>
      </>
    )
  } else if (domain) body = <DomainDetail name={domain} onBack={() => setDomain(null)} />
  else if (route === 'inbox') body = <Inbox />
  else if (route === 'complaints') body = <Complaints />
  else if (route === 'cases') body = <Cases key={caseId || 'cases'} initialCase={caseId} />
  else if (route === 'domains') body = <Domains onOpen={d => setDomain(d)} />
  else if (route === 'graph') body = <Graph onOpenCase={id => { setCaseId(id); setDomain(null); setBlocked403(false); setRoute('cases') }} />
  else if (route === 'notices') body = <Notices />
  else if (route === 'monitoring') body = <Monitoring />
  else if (route === 'settings') body = <Settings role={user.role} />
  else body = <Audit />

  return (
    <div className="app" data-theme={theme}>
      <Header user={user} theme={theme} setTheme={setTheme} model={model}
        onLogout={() => {
          api.logout().catch(() => {})
          api.setToken(null)
          setUser(null)
          setDomain(null)
          setBlocked403(false)
        }} />
      <div className="notice">
        <span className="notice-tag">NOTICE</span>
        <span>Decision-support only. AI outputs are recommendations and need human verification.</span>
      </div>
      {offline && (
        <div className="notice" style={{ background: 'var(--amber-bg)', borderBottomColor: 'var(--amber-line)', color: 'var(--amber)' }}>
          <span className="notice-tag">BACKEND NOT RUNNING</span>
          <span>Showing the seeded demo data. The API at {api.BASE_LABEL} is not answering; start it and sign in again to read the live records.</span>
        </div>
      )}
      <div className="body">
        <div className="side">
          <div className="side-label">WORKSPACE</div>
          <div className="nav">
            {NAV.map(([key, label, glyph]) => (
              <button key={key} className={route === key && !domain ? 'on' : ''}
                onClick={() => { setDomain(null); setCaseId(null); setBlocked403(false); setRoute(key) }}>
                <span className="glyph">{glyph}</span>{label}
              </button>
            ))}
            <button className={route === 'audit' ? 'on' : ''}
              onClick={() => { setDomain(null); setCaseId(null); setBlocked403(false); setRoute('audit') }}>
              <span className="glyph">▦</span>Audit log
            </button>
          </div>
          <div className="side-foot">Local only · no external requests<br />Audit log · append-only</div>
        </div>
        <div className="main">
          <NetContext.Provider value={setOffline}>{body}</NetContext.Provider>
        </div>
      </div>
    </div>
  )
}
