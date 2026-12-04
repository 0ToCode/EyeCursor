import { Link } from 'react-router-dom'
import { Compass } from 'lucide-react'
import Panel from '../components/ui/Panel'
import { EmptyState } from '../components/ui/States'

export default function NotFound() {
  return (
    <Panel>
      <EmptyState icon={Compass} title="This page does not exist"
        action={<Link to="/" className="inline-flex h-10 items-center rounded-control btn-primary px-4 text-sm font-semibold text-ink hover:brightness-110">Back to the dashboard</Link>}>
        Check the address or use the menu to find what you need.
      </EmptyState>
    </Panel>
  )
}
