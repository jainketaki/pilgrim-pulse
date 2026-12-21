import { Badge, Card, Empty, Load, SourceLink } from '../components/ui'
import { formatDate, useApi, type QuestionVisibility, type StrategyData } from '../lib/api'

const EVIDENCE = { consumer_post: 'Consumer post', brand_page: 'Brand website', ai_answer: 'AI answer' }

function VisibilityTable({ rows }: { rows: QuestionVisibility[] }) {
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Buyer question comparison">
      <table className="w-full text-sm">
        <thead className="text-left text-muted">
          <tr><th className="py-2 pr-3 font-medium">Buyer question</th><th className="py-2 pr-3 font-medium">Name Pilgrim</th><th className="py-2 font-medium">Most named competitor</th></tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((q) => (
            <tr key={q.question_id} className="align-top">
              <td className="py-2 pr-3">{q.question_text}</td>
              <td className="py-2 pr-3 whitespace-nowrap tabular-nums">{q.pilgrim_answers} of {q.answers}</td>
              <td className="py-2">{q.top_competitor ? `${q.top_competitor}, ${q.top_competitor_answers} of ${q.answers}` : 'None'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** Buyer questions where a competitor is named much more often than Pilgrim. */
export function Opportunities() {
  const state = useApi<StrategyData>('/strategy')
  return (
    <Card title="Where Pilgrim is missing" note="Best content opportunities first: the gap to a competitor counts for 70%, related consumer posts for 30%.">
      <Load state={state}>
        {({ opportunities }) => {
          const gaps = opportunities.filter((q) => q.top_competitor_answers > q.pilgrim_answers).slice(0, 8)
          return gaps.length ? <VisibilityTable rows={gaps} /> : <Empty>No gaps yet. They appear once AI answers have been measured.</Empty>
        }}
      </Load>
    </Card>
  )
}

const Line = ({ label, children }: { label: string; children: string }) => (
  <p className="mt-2 max-w-prose text-sm"><span className="font-medium">{label}:</span> {children}</p>
)

/** Concern, evidence, visibility gap, business action and content idea, in that order. */
export function Recommendations() {
  const state = useApi<StrategyData>('/strategy')
  return (
    <Card title="What Pilgrim could do" note="Suggestions only; none has been carried out. Consumer posts are about haircare in general, not complaints about Pilgrim.">
      <Load state={state}>
        {({ items, reviewed_on }) => (
          <>
            <p className="text-sm text-muted">Analysis written on {formatDate(reviewed_on)}. The counts are live.</p>
            <ul className="mt-1 divide-y divide-line">
              {items.map((i) => (
                <li key={i.id} data-basis={i.basis} data-priority={i.priority} className="py-4">
                  <h3 className="font-medium">{i.concern}</h3>
                  <p className="mt-2 flex flex-wrap gap-2">
                    <Badge>{i.basis === 'observed' ? 'Observed' : 'Idea to check'}</Badge>
                    <Badge>{i.priority} priority</Badge>
                    <Badge>{i.confidence} confidence</Badge>
                    {i.consumer_posts !== null && <Badge>{i.consumer_posts} consumer {i.consumer_posts === 1 ? 'post' : 'posts'}</Badge>}
                  </p>
                  <Line label="Business action">{i.business_action}</Line>
                  <Line label="Content action">{i.content_action}</Line>
                  <details className="mt-2 text-sm">
                    <summary className="cursor-pointer text-accent">Show evidence and visibility</summary>
                    <ul className="mt-3 grid max-w-prose gap-2 border-l-2 border-line pl-4">
                      {i.evidence.map((e) => (
                        <li key={e.text}><span className="font-medium">{EVIDENCE[e.type]}:</span> {e.text} {e.url && <SourceLink url={e.url}>Source</SourceLink>}</li>
                      ))}
                    </ul>
                    {i.questions.length > 0 && <div className="mt-3"><VisibilityTable rows={i.questions} /></div>}
                    <Line label="Possible explanation">{i.explanation}</Line>
                    <Line label="Team">{i.team}</Line>
                    <Line label="How to measure it">{i.kpi}</Line>
                  </details>
                </li>
              ))}
            </ul>
          </>
        )}
      </Load>
    </Card>
  )
}
