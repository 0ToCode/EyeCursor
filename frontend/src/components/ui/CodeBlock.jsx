import { useState } from 'react'
import { Check, Copy } from 'lucide-react'

export default function CodeBlock({ children, label }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(children)
      setCopied(true)
      setTimeout(() => setCopied(false), 1600)
    } catch {
      /* clipboard blocked: the text is still selectable */
    }
  }
  return (
    <div className="group relative rounded-xl border border-line bg-sunken">
      {label && <p className="border-b border-line px-4 py-2 text-xs text-faint">{label}</p>}
      <pre className="overflow-x-auto p-4 pr-14 font-mono text-[13px] leading-relaxed text-fg"><code>{children}</code></pre>
      <button onClick={copy} aria-label={copied ? 'Copied' : 'Copy to clipboard'}
              className="absolute right-2.5 top-2.5 grid size-8 place-items-center rounded-lg text-muted hover:bg-raised hover:text-fg"
              style={label ? { top: '2.9rem' } : undefined}>
        {copied ? <Check className="size-4 text-eye" /> : <Copy className="size-4" />}
      </button>
    </div>
  )
}
