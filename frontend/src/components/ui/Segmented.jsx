export default function Segmented({ value, onChange, options, disabled = false, label }) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex w-full rounded-control bg-sunken p-1 sm:w-auto">
      {options.map((o) => {
        const active = o.value === value
        return (
          <button key={o.value} type="button" role="radio" aria-checked={active} disabled={disabled}
                  onClick={() => onChange(o.value)}
                  className={`flex-1 rounded-lg px-4 py-1.5 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-45 sm:flex-none
                    ${active ? 'bg-raised text-fg shadow-sm ring-1 ring-line-strong' : 'text-muted hover:text-fg'}`}>
            {o.label}
          </button>
        )
      })}
    </div>
  )
}
