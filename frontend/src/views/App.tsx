import { useEffect, useState } from 'react'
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
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
      <header>
        <h1 className="text-xl font-semibold">Pilgrim Pulse</h1>
        <p className="text-sm text-muted">Hair fall and hair growth: what people ask, and whether AI answers name Pilgrim</p>
        <nav aria-label="Main" className="mt-5 flex gap-5 overflow-x-auto border-b border-line">
          {Object.entries(VIEWS).map(([name, [label]]) => (
            <a key={name} href={`#${name}`} aria-current={name === view ? 'page' : undefined}
              className={`border-b-2 pb-2 text-sm font-medium whitespace-nowrap ${name === view ? 'border-accent' : 'border-transparent text-muted hover:text-ink'}`}>
              {label}
            </a>
          ))}
        </nav>
      </header>
      <main className="mt-6"><PageGuard key={view}><View /></PageGuard></main>
    </div>
  )
}
