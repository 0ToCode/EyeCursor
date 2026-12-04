import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { AgentClient, normalizeAgentUrl, wsUrl } from '../services/api'
import { forgetConnection, loadConnection, parsePairingHash, saveConnection } from '../services/storage'
import { createAgentStore } from '../services/store'
import { useToast } from './useToast'

const AgentCtx = createContext(null)

/** Reads a pairing link (#token=...) if the address bar has one, saves it and removes it from the address bar. */
function connectionFromHash(saved) {
  const pair = parsePairingHash(window.location.hash)
  if (!pair) return null
  let url = saved.url
  if (pair.url) {
    try { url = normalizeAgentUrl(pair.url) } catch { /* keep the saved url */ }
  }
  const conn = { url, token: pair.token }
  saveConnection(conn)
  window.history.replaceState(null, '', window.location.pathname + window.location.search)
  return conn
}

function initialConnection() {
  const saved = loadConnection()
  return connectionFromHash(saved) || saved
}

export function AgentProvider({ children }) {
  const toast = useToast()
  const store = useMemo(() => createAgentStore(), [])
  const [conn, setConn] = useState(initialConnection)
  const client = useMemo(() => new AgentClient(conn), [conn])
  const wsRef = useRef(null)
  const previewWanted = useRef(0)

  const syncPreview = useCallback(() => {
    const ws = wsRef.current
    if (ws && ws.readyState === WebSocket.OPEN && store.getPhase() === 'online') {
      ws.send(JSON.stringify({ type: 'preview', enabled: previewWanted.current > 0 }))
    }
  }, [store])

  // a pairing link opened in a tab that is already showing the dashboard only changes the #fragment
  useEffect(() => {
    const onHash = () => {
      const next = connectionFromHash(loadConnection())
      if (next) setConn(next)
    }
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  // ---- websocket lifecycle with automatic reconnect
  useEffect(() => {
    if (!conn.token) { store.setPhase('no-token'); return undefined }
    let closed = false
    let timer = null
    let attempt = 0
    store.setPhase('connecting')

    const schedule = () => {
      attempt += 1
      timer = setTimeout(open, Math.min(1000 * 2 ** Math.min(attempt, 3), 8000))
    }
    function open() {
      let ws
      try { ws = new WebSocket(wsUrl(conn.url)) } catch { store.setPhase('unreachable'); schedule(); return }
      wsRef.current = ws
      ws.binaryType = 'blob'
      ws.onopen = () => ws.send(JSON.stringify({ type: 'auth', token: conn.token }))
      ws.onmessage = (e) => {
        if (typeof e.data !== 'string') {
          const old = store.setPreview(URL.createObjectURL(e.data))
          if (old) setTimeout(() => URL.revokeObjectURL(old), 1000)
          return
        }
        let msg
        try { msg = JSON.parse(e.data) } catch { return }
        if (msg.type === 'ready') { attempt = 0; store.setPhase('online'); syncPreview() }
        else if (msg.type === 'status') {
          store.applyStatus(msg.data)
          if (!msg.data.camera.running && store.getPreview()) store.setPreview(null)
        } else if (msg.type === 'log') store.appendLogs(msg.entries)
      }
      ws.onclose = (e) => {
        if (wsRef.current === ws) wsRef.current = null
        if (closed) return
        if (e.code === 4401) { store.setPhase('unauthorized'); return }
        if (e.code === 4429) { store.setPhase('unauthorized', 'rate_limited'); return }
        store.setPhase('unreachable')
        schedule()
      }
    }
    open()
    return () => { closed = true; clearTimeout(timer); wsRef.current?.close(); wsRef.current = null }
  }, [conn, store, syncPreview])

  // ---- connection management
  const setConnection = useCallback((next) => {
    const c = { url: normalizeAgentUrl(next.url), token: (next.token || '').trim() }
    saveConnection(c)
    setConn(c)
  }, [])
  const forget = useCallback(() => {
    forgetConnection()
    setConn({ url: loadConnection().url, token: '' })
  }, [])

  // ---- actions (every call reports errors as a toast and re-throws nothing: they resolve to ok/undefined)
  const run = useCallback(async (fn, success) => {
    try {
      const res = await fn()
      if (success) toast.success(typeof success === 'function' ? success(res) : success)
      return { ok: true, data: res }
    } catch (err) {
      if (err?.code === 'unauthorized') store.setPhase('unauthorized')
      toast.error(err?.message || 'Something went wrong.')
      return { ok: false, error: err }
    }
  }, [store, toast])

  const actions = useMemo(() => ({
    startCamera: () => run(() => client.startCamera()),
    stopCamera: () => run(() => client.stopCamera()),
    startCalibration: () => run(() => client.startCalibration()),
    cancelCalibration: () => run(() => client.cancelCalibration()),
    enableControl: () => run(() => client.enableControl(), 'Cursor control is on. Press F8 or Esc to stop.'),
    disableControl: () => run(() => client.disableControl(), 'Cursor control is off.'),
    emergencyStop: () => run(() => client.emergencyStop(), (r) => (r.was_enabled ? 'Emergency stop: cursor control is off.' : 'Nothing was controlling the cursor.')),
    scanCameras: () => run(() => client.scanCameras()),
    patchSettings: async (changes) => {
      const res = await run(() => client.patchSettings(changes))
      res.data?.warnings?.forEach((w) => toast.warning(w))
      return res
    },
    clearAnalytics: () => run(() => client.clearAnalytics(), 'Session history deleted.'),
  }), [client, run, toast])

  const value = useMemo(() => ({
    store, client, conn, actions, setConnection, forget,
    wantPreview: (delta) => { previewWanted.current = Math.max(0, previewWanted.current + delta); syncPreview() },
  }), [store, client, conn, actions, setConnection, forget, syncPreview])

  return <AgentCtx.Provider value={value}>{children}</AgentCtx.Provider>
}

const useCtx = () => useContext(AgentCtx)

export function useConnection() {
  const { store, conn, client, setConnection, forget } = useCtx()
  const phase = useSyncExternalStore(store.subscribe, store.getPhase)
  const reason = useSyncExternalStore(store.subscribe, store.getReason)
  return { phase, reason, online: phase === 'online', conn, client, setConnection, forget }
}

/** One part of the agent status: 'camera' | 'detection' | 'calibration' | 'control' | 'clicks' | 'session' | 'settings' | 'agent' */
export function useSlice(key) {
  const { store } = useCtx()
  return useSyncExternalStore(store.subscribe, () => store.getSlice(key))
}

export function useLogs() {
  const { store } = useCtx()
  return useSyncExternalStore(store.subscribe, store.getLogs)
}

export function useActions() {
  return useCtx().actions
}

/** Subscribes to the JPEG preview stream while the calling component is mounted. */
export function usePreview() {
  const { store, wantPreview } = useCtx()
  useEffect(() => { wantPreview(1); return () => wantPreview(-1) }, [wantPreview])
  return useSyncExternalStore(store.subscribe, store.getPreview)
}
