/** Browser storage for the agent connection and UI preferences.  Every access is guarded: storage can be blocked. */
import { DEFAULT_AGENT_URL } from './api'

const CONN_KEY = 'eyecursor.connection.v1'
const PREFS_KEY = 'eyecursor.prefs.v1'

function read(key) {
  try {
    const raw = window.localStorage.getItem(key)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}
function write(key, value) {
  try {
    window.localStorage.setItem(key, JSON.stringify(value))
  } catch {
    /* storage unavailable: the app still works for this session */
  }
}
function remove(key) {
  try {
    window.localStorage.removeItem(key)
  } catch {
    /* ignore */
  }
}

/** The agent can serve this dashboard itself; then the agent is simply the page's own origin. */
export function defaultAgentUrl(loc = window.location, envUrl = import.meta.env?.VITE_AGENT_URL) {
  if (loc.port === '8765') return loc.origin
  return envUrl || DEFAULT_AGENT_URL
}

/**
 * Pairing link format:  <dashboard>/#token=XXXX[&agent=http://127.0.0.1:8765]
 * The fragment never leaves the browser (it is not sent to any server).  Returns null if there is none.
 */
export function parsePairingHash(hash) {
  if (!hash || hash.length < 2) return null
  const params = new URLSearchParams(hash.replace(/^#/, ''))
  const token = params.get('token')
  if (!token) return null
  return { token: token.trim(), url: params.get('agent') || null }
}

export function loadConnection() {
  const saved = read(CONN_KEY)
  const url = saved?.url || defaultAgentUrl()
  return { url, token: saved?.token || '' }
}
export function saveConnection(conn) { write(CONN_KEY, conn) }
export function forgetConnection() { remove(CONN_KEY) }

export const DEFAULT_PREFS = { reduceMotion: false, showActivityLog: true, theme: 'system' }
export function loadPrefs() { return { ...DEFAULT_PREFS, ...(read(PREFS_KEY) || {}) } }
export function savePrefs(p) { write(PREFS_KEY, p) }
export function resetPrefs() { remove(PREFS_KEY) }
