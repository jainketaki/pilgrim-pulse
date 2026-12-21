import { useState } from 'react'
import { Badge, Button, Card, Empty, Load, SourceLink } from '../components/ui'
import {
  apiUrl, formatDate, useApi,
  type ContentDraft, type List, type Overview as OverviewData, type QuestionGroup, type Run, type Signal, type TrustInsight,
} from '../lib/api'

const SOURCE = { stackexchange: 'Stack Exchange', youtube: 'YouTube', reddit: 'Reddit' }
const SOURCE_STATUS = { ok: 'Collected', failed: 'Failed', disabled: 'Off until access is authorized', not_configured: 'Needs an API key' }
const RUN_STATUS = { running: 'Running', succeeded: 'Completed', partial: 'Completed with gaps', failed: 'Failed' }
const EVIDENCE = { none: 'No evidence yet', weak: 'Weak evidence', supported: 'Supported' }
const FORMAT = { faq: 'FAQ', blog_section: 'Blog section', comparison: 'Comparison' }

function Posts({ signals }: { signals: Signal[] }) {
  return (
    <ul className="mt-3 grid gap-3 border-l-2 border-line pl-4 text-sm">
      {signals.map((s) => (
        <li key={s.id}>
          <p className="max-w-prose">{s.excerpt}</p>
          <SourceLink url={s.url}>{SOURCE[s.source]}, {formatDate(s.posted_at)}</SourceLink>
        </li>
      ))}
    </ul>
  )
}

export function Overview() {
  const overview = useApi<OverviewData>('/overview')
  const runs = useApi<List<Run>>('/runs?limit=8')
  return (
    <div className="grid gap-5">
      <Load state={overview}>
        {(o) => (
          <>
            <div className="grid grid-cols-2 gap-5 lg:grid-cols-4">
              {([['Consumer posts', o.signal_count], ['Question groups', o.group_count], ['Content drafts', o.draft_count]] as const).map(([label, n]) => (
                <Card key={label}><p className="text-sm text-muted">{label}</p><p className="mt-1 text-3xl font-semibold">{n}</p></Card>
              ))}
              <Card>
                <p className="text-sm text-muted">AI answers naming Pilgrim</p>
                {o.pilgrim_share.length ? (
                  o.pilgrim_share.map((r) => (
                    <p key={r.model} className="mt-1">
                      <span className="text-xl font-semibold">{r.answers_mentioning} of {r.total_questions}</span>{' '}
                      <span className="text-xs break-all text-muted">{r.model}</span>
                    </p>
                  ))
                ) : <p className="mt-2 text-sm">Not measured yet</p>}
              </Card>
            </div>
            <Card title="Sources in the latest run">
              {o.sources.length ? (
                <ul className="divide-y divide-line text-sm">
                  {o.sources.map((s) => (
                    <li key={s.source} className="flex flex-wrap justify-between gap-2 py-2">
                      <span className="font-medium">{SOURCE[s.source]}</span>
                      <span className="text-muted">
                        {s.status === 'ok' ? `${s.inserted} new, ${s.duplicates} already stored` : SOURCE_STATUS[s.status]}
                        {s.error && `: ${s.error}`}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : <Empty>No run has finished yet. The first weekly run fills this page.</Empty>}
            </Card>
          </>
        )}
      </Load>
      <Card title="Run history" note="The pipeline runs every Monday.">
        <Load state={runs}>
          {({ items }) => items.length ? (
            <ul className="divide-y divide-line text-sm">
              {items.map((r) => (
                <li key={r.id} className="py-2">
                  <div className="flex flex-wrap justify-between gap-2">
                    <span>{new Date(r.started_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}</span>
                    <span className="text-muted">{r.trigger === 'schedule' ? 'Scheduled' : 'Manual'} · {RUN_STATUS[r.status]}</span>
                  </div>
                  {r.error && <p className="mt-1 text-muted">{r.error}</p>}
                </li>
              ))}
            </ul>
          ) : <Empty>No runs yet.</Empty>}
        </Load>
      </Card>
    </div>
  )
}

function GroupEvidence({ id }: { id: string }) {
  const state = useApi<QuestionGroup & { signals: Signal[] }>(`/question-groups/${id}`)
  return <Load state={state}>{(g) => <Posts signals={g.signals} />}</Load>
}

export function Questions() {
  const [sort, setSort] = useState('score')
  const [source, setSource] = useState('')
  const [open, setOpen] = useState<string | null>(null)
  const state = useApi<List<QuestionGroup>>(`/question-groups?sort=${sort}${source ? `&source=${source}` : ''}`)
  const select = 'rounded-md border border-line bg-surface px-2 py-1'
  return (
    <Card title="What people ask" note="Top 30 groups. Each title is a real question from the group.">
      <div className="flex flex-wrap items-center gap-4 text-sm">
        <label className="flex items-center gap-2">Sort by
          <select className={select} value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="score">frequency and recency</option><option value="mentions">most mentions</option><option value="latest">newest</option>
          </select>
        </label>
        <label className="flex items-center gap-2">Source
          <select className={select} value={source} onChange={(e) => setSource(e.target.value)}>
            <option value="">all</option><option value="youtube">YouTube</option><option value="stackexchange">Stack Exchange</option>
          </select>
        </label>
        <a className="text-accent hover:underline" href={apiUrl('/exports/questions.csv')}>Download CSV</a>
      </div>
      <Load state={state}>
        {({ items }) => items.length ? (
          <ol className="mt-3 divide-y divide-line">
            {items.map((g) => (
              <li key={g.id} className="py-3">
                <h3 className="font-medium">{g.question}</h3>
                <p className="mt-2 flex flex-wrap items-center gap-2">
                  <Badge>{g.mentions} {g.mentions === 1 ? 'post' : 'posts'}</Badge>
                  <Badge>Latest {formatDate(g.latest_date)}</Badge>
                  {g.theme && <Badge>Possible theme: {g.theme}</Badge>}
                  <Button variant="ghost" aria-expanded={open === g.id} onClick={() => setOpen(open === g.id ? null : g.id)}>
                    {open === g.id ? 'Hide posts' : 'Show posts'}
                  </Button>
                </p>
                {g.content_recommended && <p className="mt-1 text-sm text-muted">Create content: {g.recommendation_reason}</p>}
                {open === g.id && <GroupEvidence id={g.id} />}
              </li>
            ))}
          </ol>
        ) : <Empty>No question groups for this selection.</Empty>}
      </Load>
    </Card>
  )
}

function Draft({ draft }: { draft: ContentDraft }) {
  const [copied, setCopied] = useState('')
  const copy = () => navigator.clipboard.writeText(draft.markdown).then(() => setCopied('Copied'), () => setCopied('Copy failed'))
  return (
    <Card title={draft.title}>
      <p className="flex flex-wrap items-center gap-2">
        <Badge>{FORMAT[draft.format]}</Badge>
        <Badge>{draft.claims_check === 'passed' ? 'No flagged medical claims' : 'Check medical wording'}</Badge>
        <Button variant="ghost" onClick={copy}>Copy markdown</Button>
        <span role="status" className="text-sm text-muted">{copied}</span>
      </p>
      <pre className="mt-4 max-w-prose font-sans text-sm break-words whitespace-pre-wrap">{draft.markdown}</pre>
    </Card>
  )
}

export function Content() {
  const state = useApi<List<ContentDraft>>('/content-drafts')
  return (
    <Load state={state}>
      {({ items }) => items.length ? (
        <div className="grid gap-5">
          <p className="text-sm text-muted">AI-written drafts. A person should check facts and wording before publishing.</p>
          {items.map((d) => <Draft key={d.id} draft={d} />)}
        </div>
      ) : <Card title="Content drafts"><Empty>No drafts yet. They are written for recommended questions once an AI key is set.</Empty></Card>}
    </Load>
  )
}

export function Trust() {
  const state = useApi<List<TrustInsight>>('/trust-insights')
  return (
    <Card title="Trust and grievances" note="These themes are ideas being tested. Matches use keywords, so read the posts before acting.">
      <Load state={state}>
        {({ items }) => (
          <ul className="divide-y divide-line">
            {items.map((t) => (
              <li key={t.theme} className="py-4">
                <h3 className="font-medium first-letter:uppercase">{t.theme}</h3>
                <p className="mt-2 flex flex-wrap gap-2">
                  <Badge>{t.signal_count} {t.signal_count === 1 ? 'post' : 'posts'}</Badge>
                  <Badge>{EVIDENCE[t.evidence_status]}</Badge>
                </p>
                {t.recommendation && <p className="mt-2 text-sm">Suggested action: {t.recommendation}</p>}
                {t.signals.length > 0 && (
                  <details className="mt-2 text-sm"><summary className="cursor-pointer text-accent">Show recent posts</summary><Posts signals={t.signals} /></details>
                )}
              </li>
            ))}
          </ul>
        )}
      </Load>
    </Card>
  )
}
