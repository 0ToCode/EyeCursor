import { useEffect, useRef, useState } from 'react'
import { Eye, EyeOff, PlugZap } from 'lucide-react'
import { useConnection } from '../../hooks/useAgent'
import { useToast } from '../../hooks/useToast'
import { AgentClient, urlWarnings } from '../../services/api'
import Button from '../ui/Button'
import { Field, inputCls } from '../ui/Field'
import CodeBlock from '../ui/CodeBlock'

export default function ConnectDialog({ open, onClose }) {
  const { conn, setConnection, forget } = useConnection()
  const toast = useToast()
  const [url, setUrl] = useState(conn.url)
  const [token, setToken] = useState(conn.token)
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const first = useRef(null)

  useEffect(() => {
    if (!open) return undefined
    setUrl(conn.url); setToken(conn.token); setError(''); setShow(false)
    setTimeout(() => first.current?.focus(), 30)
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, conn.url, conn.token, onClose])

  if (!open) return null
  const warnings = urlWarnings(url.includes('://') ? url : `http://${url}`, window.location.protocol)

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    if (token.trim().length < 16) { setError('Paste the token printed in the agent terminal (at least 16 characters).'); return }
    setBusy(true)
    try {
      const probe = new AgentClient({ url: url.includes('://') ? url : `http://${url}`, token: token.trim() })
      const health = await probe.health()
      if (health?.app !== 'eyecursor-agent') throw new Error('That address is not an EyeCursor agent.')
      setConnection({ url, token })
      toast.success('Agent saved. Connecting…')
      onClose()
    } catch (err) {
      setError(err.code === 'unreachable'
        ? `Cannot reach the agent. Start it on this computer, and if this dashboard is hosted, restart it with --allow-origin ${window.location.origin}`
        : err.message || 'Could not connect.')
    } finally { setBusy(false) }
  }

  return (
    <div className="fixed inset-0 z-[85] grid place-items-center overflow-y-auto bg-sunken/80 p-4 backdrop-blur-sm" onMouseDown={onClose}>
      <form onSubmit={submit} onMouseDown={(e) => e.stopPropagation()} role="dialog" aria-modal="true" aria-labelledby="connect-title"
            className="dialog-in w-full max-w-lg rounded-2xl bg-panel p-6 shadow-pop">
        <div className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-xl bg-iris/15 text-iris"><PlugZap className="size-5" aria-hidden="true" /></span>
          <div>
            <h2 id="connect-title" className="text-lg font-semibold">Connect the local agent</h2>
            <p className="text-sm text-muted">The agent keeps your webcam and mouse on this computer.</p>
          </div>
        </div>
        <div className="mt-5">
          <p className="mb-2 text-sm text-muted">1. Start the agent. It prints the address and token:</p>
          <CodeBlock>python main.py --agent</CodeBlock>
        </div>
        <div className="mt-5 space-y-4">
          <Field label="Agent address" htmlFor="agent-url">
            <input ref={first} id="agent-url" className={inputCls} value={url} onChange={(e) => setUrl(e.target.value)} spellCheck="false" autoComplete="off" />
          </Field>
          <Field label="Pairing token" htmlFor="agent-token" hint="Printed in the terminal where the agent runs. Keep it secret.">
            <div className="relative">
              <input id="agent-token" className={`${inputCls} pr-11 font-mono`} type={show ? 'text' : 'password'} value={token}
                     onChange={(e) => setToken(e.target.value)} spellCheck="false" autoComplete="off" />
              <button type="button" onClick={() => setShow((s) => !s)} aria-label={show ? 'Hide token' : 'Show token'}
                      className="absolute right-1.5 top-1.5 grid size-7 place-items-center rounded-md text-muted hover:bg-raised hover:text-fg">
                {show ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
              </button>
            </div>
          </Field>
        </div>
        {warnings.map((w) => <p key={w} className="mt-3 rounded-lg bg-amber/10 px-3 py-2 text-sm text-amber">{w}</p>)}
        {error && <p role="alert" className="mt-3 rounded-lg bg-pupil/10 px-3 py-2 text-sm text-pupil">{error}</p>}
        <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
          {conn.token ? <Button type="button" variant="ghost" onClick={() => { forget(); setToken(''); toast.info('Token removed from this browser.') }}>Forget this agent</Button> : <span />}
          <div className="flex flex-col-reverse gap-2 sm:flex-row">
            <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
            <Button type="submit" variant="primary" loading={busy}>Save and connect</Button>
          </div>
        </div>
      </form>
    </div>
  )
}
