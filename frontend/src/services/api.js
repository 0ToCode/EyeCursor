/**
 * HTTP client for the local EyeCursor agent.
 * Every call (except /api/health) carries the pairing token as a Bearer header.
 */

export const DEFAULT_AGENT_URL = 'http://127.0.0.1:8765'

export class ApiError extends Error {
  constructor(code, message, status = 0) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
  }
}

/** "127.0.0.1:8765/" -> "http://127.0.0.1:8765".  Throws ApiError for unusable input. */
export function normalizeAgentUrl(input) {
  let raw = (input || '').trim()
  if (!raw) throw new ApiError('invalid_url', 'Enter the agent URL, for example http://127.0.0.1:8765.')
  if (!/^[a-z]+:\/\//i.test(raw)) raw = `http://${raw}`
  let url
  try {
    url = new URL(raw)
  } catch {
    throw new ApiError('invalid_url', 'That does not look like a URL.')
  }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') {
    throw new ApiError('invalid_url', 'The agent URL must start with http:// or https://.')
  }
  return `${url.protocol}//${url.host}`
}

export function isLoopbackHost(hostname) {
  return hostname === 'localhost' || hostname === '127.0.0.1' || hostname === '[::1]' || hostname === '::1'
}

export function wsUrl(baseUrl) {
  const u = new URL(baseUrl)
  return `${u.protocol === 'https:' ? 'wss:' : 'ws:'}//${u.host}/ws`
}

/** Describes problems with an agent URL that make connecting impossible or unsafe. */
export function urlWarnings(baseUrl, pageProtocol = 'http:') {
  const out = []
  let u
  try {
    u = new URL(baseUrl)
  } catch {
    return out
  }
  if (!isLoopbackHost(u.hostname)) {
    out.push('The agent controls your webcam and mouse and should run on this computer (127.0.0.1).')
  }
  if (pageProtocol === 'https:' && u.protocol === 'http:' && !isLoopbackHost(u.hostname)) {
    out.push('This page uses https, so browsers block a plain http agent on another address.')
  }
  return out
}

export class AgentClient {
  constructor({ url, token }) {
    this.url = url
    this.token = token
  }

  async request(method, path, body, { auth = true, signal } = {}) {
    const headers = {}
    if (auth) headers.Authorization = `Bearer ${this.token}`
    if (body !== undefined) headers['Content-Type'] = 'application/json'
    let res
    try {
      res = await fetch(`${this.url}${path}`, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
        signal,
        cache: 'no-store',
        referrerPolicy: 'no-referrer',
      })
    } catch (err) {
      if (err?.name === 'AbortError') throw err
      throw new ApiError('unreachable', 'Cannot reach the EyeCursor agent. Is it running on this computer?')
    }
    let data = null
    try {
      data = await res.json()
    } catch {
      /* non-JSON response */
    }
    if (!res.ok) {
      const e = data?.error
      throw new ApiError(e?.code || 'http_error', e?.message || `The agent answered with HTTP ${res.status}.`, res.status)
    }
    return data
  }

  health() { return this.request('GET', '/api/health', undefined, { auth: false }) }
  status() { return this.request('GET', '/api/status') }
  startCamera() { return this.request('POST', '/api/camera/start') }
  stopCamera() { return this.request('POST', '/api/camera/stop') }
  cameras() { return this.request('GET', '/api/cameras') }
  scanCameras() { return this.request('POST', '/api/cameras/scan') }
  startCalibration() { return this.request('POST', '/api/calibration/start') }
  cancelCalibration() { return this.request('POST', '/api/calibration/cancel') }
  enableControl() { return this.request('POST', '/api/control/enable', { confirm: true }) }
  disableControl() { return this.request('POST', '/api/control/disable') }
  emergencyStop() { return this.request('POST', '/api/control/emergency-stop') }
  patchSettings(changes) { return this.request('PATCH', '/api/settings', changes) }
  analytics(sessionId) {
    return this.request('GET', `/api/analytics${sessionId ? `?session=${encodeURIComponent(sessionId)}` : ''}`)
  }
  clearAnalytics() { return this.request('DELETE', '/api/analytics') }
}
