export function Field({ label, htmlFor, hint, children }) {
  return (
    <div>
      <label htmlFor={htmlFor} className="mb-1.5 block text-sm font-medium">{label}</label>
      {children}
      {hint && <p className="mt-1.5 text-sm text-muted">{hint}</p>}
    </div>
  )
}

export const inputCls =
  'h-10 w-full rounded-control border border-line-strong bg-sunken px-3 text-sm text-fg placeholder:text-faint ' +
  'focus:border-iris focus:outline-none disabled:cursor-not-allowed disabled:opacity-50'
