export default function Kbd({ children }) {
  return (
    <kbd className="inline-flex min-w-6 items-center justify-center rounded-md border border-line-strong border-b-2 bg-raised px-1.5 py-0.5 font-sans text-xs font-semibold text-fg">
      {children}
    </kbd>
  )
}
