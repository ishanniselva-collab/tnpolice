// Small client for the FastAPI backend. One function per endpoint.
// The bearer token lives in this module after POST /api/login and is sent on
// every other call. Nothing here falls back to demo data: the screens do that,
// so an unreachable backend is visible rather than silent.

export const BASE_URL = 'http://127.0.0.1:8000'

let token = null
let onUnauthorized = null
let onForbidden = null

export class ApiError extends Error {
  constructor(message, status, detail) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

export class NetworkError extends Error {
  constructor(message) {
    super(message)
    this.name = 'NetworkError'
  }
}

export function setToken(value) { token = value || null }
export function getToken() { return token }
export function setUnauthorizedHandler(fn) { onUnauthorized = fn }
export function setForbiddenHandler(fn) { onForbidden = fn }

function readDetail(payload) {
  if (!payload) return null
  if (typeof payload.detail === 'string') return payload.detail
  if (Array.isArray(payload.detail)) {
    return payload.detail.map(d => (d && d.msg ? d.msg : JSON.stringify(d))).join('; ')
  }
  return null
}

async function request(path, options = {}) {
  const { method = 'GET', body, quiet = false, raw = false } = options
  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`

  let response
  try {
    response = await fetch(BASE_URL + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body)
    })
  } catch (error) {
    throw new NetworkError(`Backend not reachable at ${BASE_URL}`)
  }

  if (!response.ok) {
    let payload = null
    try { payload = await response.json() } catch (error) { payload = null }
    const detail = readDetail(payload) || `${response.status} ${response.statusText}`
    if (!quiet) {
      if (response.status === 401 && onUnauthorized) onUnauthorized()
      if (response.status === 403 && onForbidden) onForbidden()
    }
    throw new ApiError(detail, response.status, detail)
  }

  if (raw) return response
  const text = await response.text()
  return text ? JSON.parse(text) : null
}

const enc = value => encodeURIComponent(value)

// auth
export async function login(email, password) {
  const payload = await request('/api/login', {
    method: 'POST',
    body: { email, password },
    quiet: true
  })
  setToken(payload.token)
  return payload
}
export function me() { return request('/api/me') }
export function logout() { return request('/api/logout', { method: 'POST', quiet: true }) }
export function health() { return request('/api/health') }

// reads
export function complaints(params = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') query.set(key, value)
  })
  const suffix = query.toString()
  return request('/api/complaints' + (suffix ? `?${suffix}` : ''))
}
export function complaint(id) { return request(`/api/complaints/${enc(id)}`) }
export function cases() { return request('/api/cases') }
export function caseById(id) { return request(`/api/cases/${enc(id)}`) }
export function domains() { return request('/api/domains') }
export function domain(name) { return request(`/api/domains/${enc(name)}`) }
export function graph() { return request('/api/graph') }
export function notices() { return request('/api/notices') }
export function monitoring() { return request('/api/monitoring') }
export function alerts() { return request('/api/alerts') }
export function audit(params = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') query.set(key, value)
  })
  const suffix = query.toString()
  return request('/api/audit' + (suffix ? `?${suffix}` : ''))
}
export function settings() { return request('/api/settings') }
export function saveSettings(changes) {
  return request('/api/settings', { method: 'PUT', body: changes })
}

// writes
export function verify(payload) {
  return request('/api/verifications', { method: 'POST', body: payload, quiet: true })
}
export function generateNotice(domainName) {
  return request(`/api/notices/${enc(domainName)}/generate`, { method: 'POST', quiet: true })
}
export function createCase(payload) {
  return request('/api/cases', { method: 'POST', body: payload, quiet: true })
}
export function mergeCase(caseId, otherCaseId) {
  return request(`/api/cases/${enc(caseId)}/merge`, {
    method: 'POST', body: { case_id: otherCaseId }, quiet: true
  })
}
export function splitCase(caseId, complaintId) {
  return request(`/api/cases/${enc(caseId)}/split`, {
    method: 'POST', body: { complaint_id: complaintId }, quiet: true
  })
}

// downloads: the bearer token cannot ride on a plain <a href>, so fetch the
// bytes and hand them to the browser as a blob.
function filenameFrom(response, fallback) {
  const header = response.headers.get('Content-Disposition') || ''
  const match = header.match(/filename="?([^";]+)"?/i)
  return match ? match[1] : fallback
}

export async function download(path, fallbackName) {
  const response = await request(path, { raw: true, quiet: true })
  const blob = await response.blob()
  const name = filenameFrom(response, fallbackName)
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 4000)
  return { name, size: blob.size, type: blob.type }
}

export function exportTable(kind, format = 'csv') {
  return download(`/api/export/${kind}?format=${format}`, `${kind}.${format}`)
}
export function exportAudit() {
  return download('/api/audit/export', 'audit_log.csv')
}

// One object, so callers can use api.case(id) the way the endpoint list reads.
const api = {
  BASE_URL, ApiError, NetworkError,
  login, me, logout, health,
  complaints, complaint, cases, case: caseById, domains, domain, graph,
  notices, monitoring, alerts, audit, settings, saveSettings,
  verify, generateNotice, createCase, mergeCase, splitCase,
  download, exportTable, exportAudit,
  setToken, getToken, setUnauthorizedHandler, setForbiddenHandler
}
export default api
