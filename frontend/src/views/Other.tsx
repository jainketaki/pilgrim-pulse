import { Activity, FilePenLine, MessagesSquare, MessageCircleQuestion } from 'lucide-react'
import { useState } from 'react'
import { Badge, Button, Card, Empty, ExportButton, Load, SourceLink } from '../components/ui'
import { formatDate, useApi, type List, type Overview as OverviewData, type Question, type Run, type Signal, type TrustInsight } from '../lib/api'
import { Recommendations } from './Strategy'

const SOURCE = { stackexchange: 'Stack Exchange', youtube: 'YouTube', reddit: 'Reddit' }
const SOURCE_STATUS = { ok: 'Collected', failed: 'Failed', disabled: 'Off until access is authorized', not_configured: 'Needs an API key' }
const RUN_STATUS = { running: 'Running', succeeded: 'Completed', partial: 'Completed with gaps', failed: 'Failed' }
const INTENT = {
  product_choice: 'Choosing a product', effectiveness: 'Does it work', cause: 'Causes', how_to: 'How to', safety: 'Safety', other: 'Other',
}
const LEVEL = { low: 'Low', medium: 'Medium', high: 'High' }
const CATEGORY = { hair_fall: 'Hair fall', hair_growth: 'Hair growth' }

function Posts({ signals }: { signals: Signal[] }) {
  return (
    <ul className="mt-3 grid gap-3 border-l-2 border-line pl-4 text-sm">
      {signals.map((s) => (
        <li key={s.id}>
          <p className="font-medium">{s.question_text}</p>
          {s.normalized_text !== s.question_text && <p className="max-w-prose break-words">{s.normalized_text}</p>}
          <SourceLink url={s.canonical_url}>{SOURCE[s.source]}, {formatDate(s.published_at)}</SourceLink>
        </li>
      ))}
    </ul>
  )
}

/** What each source and AI model did in a run. Parts can be missing if the run is active or crashed. */
function RunDetails({ run }: { run: Run | null }) {
  if (!run) return <Empty>No run has finished yet. The first weekly run fills this page.</Empty>
  if (run.status === 'running') return <Empty>A run is in progress. Details appear here when it finishes.</Empty>
  const models = Object.entries(run.counters.ai_answers ?? {})
  return (
    <ul className="divide-y divide-line text-sm">
      {(run.counters.sources ?? []).map((s) => (
        <li data-status={s.status} key={s.source} className="flex flex-wrap justify-between gap-2 py-2">
          <span className="font-medium">{SOURCE[s.source]}</span>
          <span className="text-muted">
            {s.status === 'ok' ? `${s.inserted} new, ${s.duplicates} already stored` : SOURCE_STATUS[s.status]}
            {s.error && `: ${s.error}`}
          </span>
        </li>
      ))}
      {!run.counters.sources && <li className="py-2">This run stopped before it collected anything.</li>}
      {models.map(([model, n]) => (
        <li key={model} className="flex flex-wrap justify-between gap-2 py-2">
          <span className="font-medium break-all">{model}</span>
          <span className="text-muted">
            {n.ok} answers{n.failed > 0 && `, ${n.failed} failed`}{n.skipped > 0 && `, ${n.skipped} skipped at the time limit`}
          </span>
        </li>
      ))}
      {!models.length && (
        <li className="flex flex-wrap justify-between gap-2 py-2">
          <span className="font-medium">AI models</span><span className="text-muted">Not measured in this run</span>
        </li>
      )}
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
            {o.latest_run && (
              <div className="run-summary flex flex-wrap items-center gap-3 text-sm">
                <Activity size={17} aria-hidden />
                <span>Latest run</span>
                <span className="status" data-status={o.latest_run.status}>{RUN_STATUS[o.latest_run.status]}</span>
                <span className="text-muted">
                  {o.latest_run.finished_at ? 'Finished' : 'Started'}{' '}
                  {new Date(o.latest_run.finished_at ?? o.latest_run.started_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}
                </span>
              </div>
            )}
            <div className="metrics grid">
              {([
                ['Consumer posts', o.signal_count, MessagesSquare],
                ['Question groups', o.question_group_count, MessageCircleQuestion],
                ['Content drafts', o.content_draft_count, FilePenLine],
              ] as const).map(([label, n, Icon]) => (
                <Card key={label}>
                  <Icon aria-hidden />
                  <p className="text-sm text-muted">{label}</p>
                  <p className="metric-value">{n}</p>
                </Card>
              ))}
            </div>
            <div className="run-panels grid gap-5">
              <Card className="mentions" title="AI answers naming Pilgrim">
                {o.pilgrim_visibility.length ? (
                  o.pilgrim_visibility.map((r) => (
                    <p key={r.model} className="model-result">
                      <span className="text-xl font-semibold">{r.answers_mentioning} of {r.total_questions}</span>{' '}
                      <span className="text-xs break-all text-muted">{r.model}</span>
                    </p>
                  ))
                ) : <p className="mt-2 text-sm">Not measured yet</p>}
              </Card>
              <Card title="Sources in the latest run"><RunDetails run={o.latest_run} /></Card>
            </div>
          </>
        )}
      </Load>
      <Card title="Run history" note="The pipeline runs every Monday.">
        <Load state={runs}>
          {({ items }) => items.length ? (
            <ul className="divide-y divide-line text-sm">
              {items.map((r) => (
                <li key={r.run_id} className="py-2">
                  <div className="flex flex-wrap justify-between gap-2">
                    <span>{new Date(r.started_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}</span>
                    <span className="status" data-status={r.status}>{r.trigger === 'schedule' ? 'Scheduled' : 'Manual'} · {RUN_STATUS[r.status]}</span>
                  </div>
                  {r.errors.map((e, i) => <p key={i} className="run-error mt-1">{e.message}</p>)}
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
  const state = useApi<Question & { signals: Signal[] }>(`/questions/${id}`)
  return <Load state={state}>{(g) => <Posts signals={g.signals} />}</Load>
}

export function Questions() {
  const [sort, setSort] = useState('rank')
  const [source, setSource] = useState('')
  const [category, setCategory] = useState('')
  const [intent, setIntent] = useState('')
  const [limit, setLimit] = useState(30)
  const [open, setOpen] = useState<string | null>(null)
  const filters = Object.entries({ source, category, intent }).filter(([, value]) => value)
  const state = useApi<List<Question>>(`/questions?${new URLSearchParams([['sort', sort], ['limit', String(limit)], ...filters])}`)
  const select = 'rounded-md border border-line bg-surface px-2 py-1'
  return (
    <Card title="What people ask" note="Similar questions are grouped. Each title is a real question from the group.">
      <div className="filters flex flex-wrap items-end gap-3 text-sm">
        <label className="flex items-center gap-2">Sort by
          <select className={select} value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="rank">frequency and recency</option><option value="mentions">most mentions</option><option value="latest">newest</option>
          </select>
        </label>
        <label className="flex items-center gap-2">Source
          <select className={select} value={source} onChange={(e) => setSource(e.target.value)}>
            <option value="">all</option><option value="youtube">YouTube</option><option value="stackexchange">Stack Exchange</option>
          </select>
        </label>
        <label className="flex items-center gap-2">Topic
          <select className={select} value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">all</option>{Object.entries(CATEGORY).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="flex items-center gap-2">Type
          <select className={select} value={intent} onChange={(e) => setIntent(e.target.value)}>
            <option value="">all</option>{Object.entries(INTENT).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <ExportButton path="/exports/questions" name="questions.csv" />
      </div>
      <Load state={state}>
        {({ items, total }) => items.length ? (
          <>
          <p className="mt-4 text-sm text-muted">Showing {items.length} of {total}</p>
          <ol className="mt-1 divide-y divide-line">
            {items.map((g) => (
              <li key={g.group_id} className="py-3">
                <h3 className="font-medium">{g.canonical_question}</h3>
                <p className="mt-2 flex flex-wrap items-center gap-2">
                  <Badge>{g.mentions} {g.mentions === 1 ? 'post' : 'posts'}</Badge>
                  <Badge>Latest {formatDate(g.latest_at)}</Badge>
                  <Badge>{CATEGORY[g.category]}</Badge>
                  <Badge>{INTENT[g.intent]}</Badge>
                  <Button variant="ghost" aria-expanded={open === g.group_id} onClick={() => setOpen(open === g.group_id ? null : g.group_id)}>
                    {open === g.group_id ? 'Hide posts' : 'Show posts'}
                  </Button>
                </p>
                {g.content_recommended && <p className="mt-1 text-sm text-muted">Create content: ranked #{g.rank} for how often and how recently people ask.</p>}
                {open === g.group_id && <GroupEvidence id={g.group_id} />}
              </li>
            ))}
          </ol>
          {total > items.length && limit < 100 && <Button className="mt-3" onClick={() => setLimit(100)}>Show {Math.min(total, 100)} groups</Button>}
          </>
        ) : <Empty>{filters.length ? 'No question groups match these filters.' : 'No question groups yet. They appear after the first run.'}</Empty>}
      </Load>
    </Card>
  )
}

export function Trust() {
  const state = useApi<List<TrustInsight> & { no_evidence: string[] }>('/trust-insights')
  return (
    <div className="grid gap-5">
    <Recommendations />
    <Card title="Trust and grievances" note="These themes are ideas being tested. Matches use keywords, so read the posts before acting.">
      <Load state={state}>
        {({ items, no_evidence }) => (
          <ul className="divide-y divide-line">
            {items.map((t) => (
              <li key={t.insight_id} className="py-4">
                <h3 className="font-medium first-letter:uppercase">{t.concern_category}</h3>
                <p className="mt-2 flex flex-wrap gap-2">
                  <Badge>{t.evidence_count} {t.evidence_count === 1 ? 'post' : 'posts'}</Badge>
                  <Badge>{LEVEL[t.confidence]} confidence</Badge>
                  <Badge>{LEVEL[t.severity]} severity (our judgement)</Badge>
                </p>
                <p className="mt-2 text-sm">Suggested action: {t.suggested_action}</p>
                {t.evidence.length > 0 && (
                  <details className="mt-2 text-sm">
                    <summary className="cursor-pointer text-accent">
                      {t.evidence_count > t.evidence.length ? `Show the ${t.evidence.length} newest posts` : 'Show posts'}
                    </summary>
                    <Posts signals={t.evidence} />
                  </details>
                )}
              </li>
            ))}
            {no_evidence.map((concern) => (
              <li data-basis="hypothesis" key={concern} className="py-4">
                <h3 className="font-medium first-letter:uppercase">{concern}</h3>
                <p className="mt-2 flex flex-wrap gap-2"><Badge>0 posts</Badge><Badge>No evidence yet</Badge></p>
              </li>
            ))}
          </ul>
        )}
      </Load>
    </Card>
    </div>
  )
}
