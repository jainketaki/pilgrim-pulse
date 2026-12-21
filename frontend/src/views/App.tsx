import { useEffect, useState } from 'react'
import { ChartNoAxesCombined, FilePenLine, LayoutDashboard, MessagesSquare, ShieldCheck, type LucideIcon } from 'lucide-react'
import { PageGuard } from '../components/ui'
import { ContentStudio } from './ContentStudio'
import { Overview, Questions, Trust } from './Other'
import { Visibility } from './Visibility'

const VIEWS = {
  overview: ['Overview', Overview],
  questions: ['Questions', Questions],
  visibility: ['AI visibility', Visibility],
  content: ['Content Studio', ContentStudio],
  trust: ['Trust and actions', Trust],
} as const
type ViewName = keyof typeof VIEWS
const icons: Record<string, LucideIcon> = {
  overview: LayoutDashboard, questions: MessagesSquare, visibility: ChartNoAxesCombined,
  content: FilePenLine, trust: ShieldCheck,
}

const fromHash = (): ViewName => {
  const name = window.location.hash.slice(1)
  return Object.hasOwn(VIEWS, name) ? (name as ViewName) : 'overview'
}

export default function App() {
  const [view, setView] = useState(fromHash)
  useEffect(() => {
    const update = () => setView(fromHash())
    window.addEventListener('hashchange', update)
    return () => window.removeEventListener('hashchange', update)
  }, [])
  const View = VIEWS[view][1]
  return (
    <div className="dashboard">
      <header className="sidebar">
        <div className="identity">
          <span className="brand-mark" aria-hidden="true" />
          <div><div className="wordmark">Pilgrim <em>Pulse</em></div>
            <p>GEO &amp; Consumer Intelligence</p>
          </div>
        </div>
        <nav aria-label="Main">
          {Object.entries(VIEWS).map(([name, [label]]) => {
            const Icon = icons[name] ?? ChartNoAxesCombined
            return (
              <a key={name} href={`#${name}`} aria-current={name === view ? 'page' : undefined}
                className="flex items-center gap-3 text-sm font-medium whitespace-nowrap">
                <Icon size={18} strokeWidth={1.7} aria-hidden />{label}
              </a>
            )
          })}
        </nav>
      </header>
      <main className="workspace" data-view={view}>
        <div className="page-heading">
          <h1>{VIEWS[view][0]}</h1>
          <p className="text-sm text-muted">Hair fall and hair growth: what people ask, and whether AI answers name Pilgrim</p>
        </div>
        <PageGuard key={view}><View /></PageGuard>
      </main>
      <footer>Independent recruitment challenge prototype. Not an official Pilgrim product.</footer>
    </div>
  )
}
