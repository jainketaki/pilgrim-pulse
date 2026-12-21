import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, LabelList, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Badge, Card, Empty, ExportButton, LatestProblem, Load, SourceLink } from '../components/ui'
import { formatDate, useApi, type AiAnswer, type List, type ShareOfVoice, type VisibilityData } from '../lib/api'
import { Opportunities } from './Strategy'

const percent = (r: ShareOfVoice) => Math.round((100 * r.answers_mentioning) / r.total_questions)
// Two runs can share a date, so the time keeps them apart.
const runLabel = (iso: string) => new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
const SERIES = ['var(--series-1)', 'var(--series-2)', 'var(--series-3)']
const brandColors: Record<string, string> = {
  Pilgrim: 'var(--series-1)', Minimalist: '#61758b', Mamaearth: '#75865b',
  'The Derma Co': '#ad694d', Plum: '#92677a', 'WOW Skin Science': '#a17d38',
}
const tick = { fill: 'var(--color-muted)', fontSize: 12 }
const tooltip = {
  contentStyle: { background: 'var(--color-surface)', border: '1px solid var(--color-line)', borderRadius: 8 },
  labelStyle: { color: 'var(--color-ink)' },
  itemStyle: { color: 'var(--color-ink)' },
}

function Latest({ rows }: { rows: ShareOfVoice[] }) {
  const data = rows.map((r) => ({ ...r, percent: percent(r) })).sort((a, b) => b.percent - a.percent || a.brand.localeCompare(b.brand))
  return (
    <>
      <div className="h-64">
        <ResponsiveContainer>
          <BarChart data={data} layout="vertical" margin={{ left: 8, right: 44 }}>
            <XAxis type="number" domain={[0, 100]} hide />
            <YAxis type="category" dataKey="brand" width={128} tick={tick} axisLine={false} tickLine={false} />
            <Tooltip {...tooltip} cursor={{ fill: 'var(--color-page)' }} formatter={(v) => [`${v}%`, 'Answers naming the brand']} />
            <Bar dataKey="percent" barSize={16} minPointSize={1} radius={[0, 4, 4, 0]} isAnimationActive={false}>
              {data.map((r) => (
                <Cell key={r.brand} fill={brandColors[r.brand] ?? 'var(--color-axis)'} />
              ))}
              <LabelList dataKey="percent" position="right" formatter={(v) => `${v}%`} fill="var(--color-ink)" fontSize={12} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="text-sm text-muted">
        {data[0].total_questions} answers measured on {formatDate(data[0].run_at)}.
        {data[0].failed_questions > 0 && ` ${data[0].failed_questions} questions failed and are left out.`}
      </p>
    </>
  )
}

function Trend({ rows, models }: { rows: ShareOfVoice[]; models: string[] }) {
  const byRun = new Map<string, Record<string, string | number>>()
  for (const r of rows.filter((r) => r.brand === 'Pilgrim'))
    byRun.set(r.run_id, { ...byRun.get(r.run_id), date: runLabel(r.run_at), [r.model]: percent(r) })
  if (byRun.size < 2) return <Empty>A trend needs at least two measured runs. There {byRun.size === 1 ? 'is one' : 'are none'} so far.</Empty>
  return (
    <div className="trend h-64">
      <ResponsiveContainer>
        <LineChart data={[...byRun.values()]} margin={{ right: 16 }}>
          <CartesianGrid vertical={false} stroke="var(--color-line)" />
          <XAxis dataKey="date" interval="preserveStartEnd" padding={{ left: 56, right: 56 }} tick={tick} stroke="var(--color-axis)" tickLine={false} />
          <YAxis domain={[0, 100]} unit="%" tick={tick} width={44} axisLine={false} tickLine={false} />
          <Tooltip {...tooltip} formatter={(v) => `${v}%`} />
          {models.length > 1 && <Legend formatter={(v) => <span className="text-ink text-xs">{v}</span>} />}
          {models.map((m, i) => (
            <Line key={m} dataKey={m} stroke={SERIES[i % SERIES.length]} strokeWidth={2} dot={{ r: 4 }} connectNulls isAnimationActive={false} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

function Answers() {
  const [brand, setBrand] = useState('')
  const state = useApi<List<AiAnswer>>(`/visibility/answers?limit=40${brand ? `&brand=${encodeURIComponent(brand)}` : ''}`)
  return (
    <Card title="AI answers" note="The full recorded answers behind the numbers.">
      <label className="flex items-center gap-2 text-sm">
        Show
        <select value={brand} onChange={(e) => setBrand(e.target.value)} className="rounded-md border border-line bg-surface px-2 py-1">
          <option value="">all answers</option>
          {['Pilgrim', 'Minimalist', 'Mamaearth', 'The Derma Co', 'Plum', 'WOW Skin Science'].map((b) => (
            <option key={b} value={b}>answers naming {b}</option>
          ))}
        </select>
      </label>
      <Load state={state}>
        {({ items, total }) =>
          items.length ? (
            <>
            {total > items.length && <p className="mt-3 text-sm text-muted">Showing the newest {items.length} of {total}.</p>}
            <ul className="mt-3 divide-y divide-line">
              {items.map((a) => (
                <li key={a.answer_id} className="py-3">
                  <details>
                    <summary className="cursor-pointer font-medium">{a.question_text}</summary>
                    <p className="mt-3 max-w-prose text-sm whitespace-pre-wrap">{a.raw_answer ?? `This question failed, so it is left out of the numbers. Reason: ${a.error ?? 'not recorded'}.`}</p>
                    {a.brand_mentions.some((m) => m.mentioned) && (
                      <ul className="mt-3 grid max-w-prose gap-1 border-l-2 border-line pl-4 text-sm">
                        {a.brand_mentions.filter((m) => m.mentioned).map((m) => (
                          <li key={m.brand}><span className="font-medium">{m.brand}{m.recommended && ' (recommended)'}:</span> {m.context}</li>
                        ))}
                      </ul>
                    )}
                    {a.citations.length > 0 && (
                      <p className="mt-3 flex flex-wrap gap-3 text-sm">
                        {a.citations.map((c, i) => <SourceLink key={i} url={c.url}>{c.title || `Source ${i + 1}`}</SourceLink>)}
                      </p>
                    )}
                  </details>
                  <p className="mt-2 flex flex-wrap gap-2">
                    <Badge>{a.model}</Badge>
                    <Badge>{formatDate(a.asked_at)}</Badge>
                    <Badge>{a.status === 'failed' ? 'Failed' : a.brand_mentions.filter((m) => m.mentioned).map((m) => m.brand).join(', ') || 'No tracked brand named'}</Badge>
                  </p>
                </li>
              ))}
            </ul>
            </>
          ) : (
            <Empty>{brand ? `No recorded answer names ${brand}.` : 'No AI answers recorded yet.'}</Empty>
          )
        }
      </Load>
    </Card>
  )
}

export function Visibility() {
  const state = useApi<VisibilityData>('/visibility')
  return (
    <div className="grid gap-5">
      <Load state={state}>
        {({ share_of_voice: items }) => {
          const version = items.at(-1)?.benchmark_version
          const valid = items.filter((r) => r.total_questions > 0 && r.benchmark_version === version)
          const models = [...new Set(valid.map((r) => r.model))].sort()
          if (!models.length)
            return (
              <Card title="Share of voice">
                <Empty>
                  <p>AI visibility has not been measured yet. It is recorded on the next run that gets answers from Gemini or Groq.</p>
                  <LatestProblem steps={['visibility']} />
                </Empty>
              </Card>
            )
          return (
            <>
              <div><ExportButton path="/exports/share-of-voice" name="share_of_voice.csv" /></div>
              <div className="chart-grid grid gap-5">
                {models.map((m) => {
                  const last = valid.filter((r) => r.model === m).at(-1)!
                  return (
                    <Card key={m} title={m} note={`Share of answers that name each brand. ${m.includes('web search') ? 'Uses live web search.' : 'Answers from memory, so this is an indicator and not a live search ranking.'}`}>
                      <Latest rows={valid.filter((r) => r.model === m && r.run_id === last.run_id)} />
                    </Card>
                  )
                })}
              </div>
              <Card title="Pilgrim over time" note={`Same fixed questions every run (benchmark version ${version}).`}>
                <div className="trend-scroll" tabIndex={0} role="region" aria-label="Pilgrim over time">
                  <Trend rows={valid} models={models} />
                </div>
              </Card>
            </>
          )
        }}
      </Load>
      <Opportunities />
      <Card title="Sources behind the AI answers" note="Websites returned by the AI model's own web search. Models without web search give no sources.">
        <Load state={state}>
          {({ cited_sources: items }) =>
            items.length ? (
              <table className="w-full text-sm">
                <thead className="text-left text-muted">
                  <tr><th className="py-2 font-medium">Website</th><th className="py-2 text-right font-medium">Answers where it appeared</th></tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {items.map((c) => (
                    <tr key={c.source}>
                      <td className="py-2"><span className="break-all">{c.source}</span> {/(^|[./])discoverpilgrim\.com/.test(c.source) && <Badge>Pilgrim site</Badge>}</td>
                      <td className="py-2 text-right tabular-nums">{c.answers_citing}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <Empty>No sources recorded yet.</Empty>
            )
          }
        </Load>
      </Card>
      <Answers />
      <Card title="Benchmark questions" note="The same questions in every run, and none names a brand. The web search model gets only the first few, because its free allowance is small.">
        <Load state={state}>
          {({ benchmark }) => (
            <details className="text-sm">
              <summary className="cursor-pointer text-accent">Show all {benchmark.length} questions</summary>
              <ol className="mt-3 grid list-decimal gap-1 pl-6">{benchmark.map((q) => <li key={q.question_id}>{q.question_text}</li>)}</ol>
            </details>
          )}
        </Load>
      </Card>
    </div>
  )
}
