export default function Toggle({ checked, onChange, disabled = false, label, description, id }) {
  const labelId = `${id}-label`
  return (
    <div className="flex items-start justify-between gap-6">
      <div className="min-w-0">
        <p id={labelId} className="text-sm font-medium">{label}</p>
        {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
      </div>
      <button
        id={id} type="button" role="switch" aria-checked={checked} aria-labelledby={labelId} disabled={disabled}
        onClick={() => onChange(!checked)}
        className={`relative mt-0.5 h-6 w-11 shrink-0 rounded-full transition-colors disabled:cursor-not-allowed disabled:opacity-45
          ${checked ? 'bg-iris-deep' : 'bg-raised border border-line-strong'}`}
      >
        <span className={`absolute top-0.5 size-5 rounded-full bg-fg shadow transition-[left] duration-150 ${checked ? 'left-[22px]' : 'left-0.5'}`} />
      </button>
    </div>
  )
}
