/**
 * Tiny external store for the live agent data.
 *
 * The agent pushes a full status ~15 times per second.  To avoid re-rendering the whole UI each time, the
 * status is split into slices (camera, detection, calibration, ...) and a slice keeps its object identity
 * while its content is unchanged, so components that read one slice only re-render when that slice changes.
 */
export function createAgentStore() {
  let state = freshState()
  let cache = {}
  const listeners = new Set()

  function freshState() {
    return { phase: 'no-token', reason: null, slices: {}, logs: [], preview: null }
  }
  const emit = () => listeners.forEach((l) => l())
  const set = (patch) => {
    state = { ...state, ...patch }
    emit()
  }

  return {
    subscribe(listener) {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
    getPhase: () => state.phase,
    getReason: () => state.reason,
    getSlice: (key) => state.slices[key] ?? null,
    getLogs: () => state.logs,
    getPreview: () => state.preview,

    setPhase(phase, reason = null) {
      if (state.phase === phase && state.reason === reason) return
      if (phase !== 'online') {
        cache = {}
        set({ phase, reason, slices: {}, logs: [], preview: null })
      } else {
        set({ phase, reason })
      }
    },

    applyStatus(next) {
      let changed = false
      const slices = { ...state.slices }
      for (const key of Object.keys(next)) {
        const sig = JSON.stringify(next[key])
        if (cache[key] !== sig) {
          cache[key] = sig
          slices[key] = next[key]
          changed = true
        }
      }
      if (changed) set({ slices })
    },

    appendLogs(entries) {
      if (!entries?.length) return
      const lastId = state.logs.length ? state.logs[state.logs.length - 1].id : 0
      const fresh = entries.filter((e) => e.id > lastId)
      if (fresh.length) set({ logs: [...state.logs, ...fresh].slice(-200) })
    },

    /** Returns the previous preview URL so the caller can revoke it. */
    setPreview(url) {
      const old = state.preview
      if (old === url) return null
      set({ preview: url })
      return old
    },
  }
}
