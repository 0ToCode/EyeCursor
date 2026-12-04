import { useCallback, useEffect, useRef, useState } from 'react'
import { useConnection } from './useAgent'

/** Loads /api/analytics once and then every `pollMs` while the agent is online. */
export function useAnalytics({ sessionId = null, pollMs = 0 } = {}) {
  const { client, online } = useConnection()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const alive = useRef(true)

  const load = useCallback(async () => {
    if (!online) return
    try {
      const d = await client.analytics(sessionId)
      if (alive.current) { setData(d); setError(null) }
    } catch (e) {
      if (alive.current) setError(e)
    } finally {
      if (alive.current) setLoading(false)
    }
  }, [client, online, sessionId])

  useEffect(() => {
    alive.current = true
    if (!online) { setLoading(false); return undefined }
    setLoading(true)
    load()
    const t = pollMs > 0 ? setInterval(load, pollMs) : null
    return () => { alive.current = false; if (t) clearInterval(t) }
  }, [online, load, pollMs])

  return { data, error, loading, reload: load }
}
