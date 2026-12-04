export default function Panel({ as: Tag = 'section', className = '', children, ...rest }) {
  return <Tag className={`rounded-panel border border-line surface ${className}`} {...rest}>{children}</Tag>
}

export function PanelHeader({ title, description, action, icon: Icon, className = '' }) {
  return (
    <div className={`flex items-start justify-between gap-4 px-5 pt-5 ${className}`}>
      <div className="flex min-w-0 items-start gap-3">
        {Icon && <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg bg-raised text-iris"><Icon className="size-4" aria-hidden="true" /></span>}
        <div className="min-w-0">
          <h2 className="text-[15px] font-semibold leading-tight">{title}</h2>
          {description && <p className="mt-1 text-sm text-muted">{description}</p>}
        </div>
      </div>
      {action}
    </div>
  )
}
