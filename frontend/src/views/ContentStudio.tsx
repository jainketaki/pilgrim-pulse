import { Copy, Download } from 'lucide-react'
import { useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Badge, Button, Card, Empty, LatestProblem, Load, SourceLink } from '../components/ui'
import { formatDate, saveFile, useApi, type ContentDraft, type List } from '../lib/api'

const FORMAT = { faq: 'FAQ', blog_section: 'Blog section', comparison: 'Comparison' }
const REVIEW = { pending_review: 'Waiting for review', needs_changes: 'Needs changes', approved: 'Approved', rejected: 'Rejected' }

// The card already shows the title and the source links, so the preview leaves them out.
const previewText = (markdown: string) => markdown.replace(/^\s*#\s+.+\n/, '').split('\n## Source discussions\n')[0]
const fileName = (title: string) => `${title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) || 'draft'}.md`
const linkLabel = (url: string) => (URL.canParse(url) ? new URL(url).hostname.replace(/^www\./, '') : url)

function Draft({ draft }: { draft: ContentDraft }) {
  const [raw, setRaw] = useState(false)
  const [copied, setCopied] = useState('')
  const copy = () => navigator.clipboard.writeText(draft.markdown).then(() => setCopied('Copied'), () => setCopied('Copy failed'))
  return (
    <Card className="draft" title={draft.title}>
      <p className="flex flex-wrap items-center gap-2">
        <Badge>{FORMAT[draft.format]}</Badge>
        <Badge>{draft.origin === 'edited' ? 'Edited and sourced' : 'First AI draft'}</Badge>
        <Badge>{REVIEW[draft.review_status]}</Badge>
        <Badge>{formatDate(draft.created_at)}</Badge>
      </p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <Button aria-pressed={raw} onClick={() => setRaw(!raw)}>{raw ? 'Show preview' : 'Show markdown'}</Button>
        <Button className="primary" onClick={() => saveFile(new Blob([draft.markdown], { type: 'text/markdown;charset=utf-8' }), fileName(draft.title))}>
          <Download className="size-4" aria-hidden />Download
        </Button>
        <Button onClick={copy}><Copy className="size-4" aria-hidden />Copy</Button>
        <span role="status" className="text-sm text-muted">{copied}</span>
      </div>
      {raw ? (
        <pre className="mt-4 max-w-prose font-mono text-sm break-words whitespace-pre-wrap">{draft.markdown}</pre>
      ) : (
        // react-markdown ignores raw HTML, so text written by an AI cannot run code here.
        <div className="markdown mt-4 max-w-prose text-sm">
          <Markdown remarkPlugins={[remarkGfm]} components={{ a: ({ href, children }) => <SourceLink url={href ?? ''}>{children}</SourceLink>, img: () => null }}>
            {previewText(draft.markdown)}
          </Markdown>
        </div>
      )}
      <div className="references">
        <h3 className="mt-5 text-sm font-semibold">Based on these discussions</h3>
        <ul className="mt-2 grid gap-1 text-sm">
          {draft.evidence_links.map((url, i) => <li key={url}><SourceLink url={url}>Discussion {i + 1} on {linkLabel(url)}</SourceLink></li>)}
        </ul>
      </div>
    </Card>
  )
}

export function ContentStudio() {
  const state = useApi<List<ContentDraft>>('/content')
  return (
    <Load state={state}>
      {({ items, total }) => items.length ? (
        <div className="grid gap-5">
          <p className="workspace-note text-sm text-muted">
            AI-written drafts. Edited ones come first and link to their references. A person should check facts and wording before publishing.
            {total > items.length && ` Showing the newest ${items.length} of ${total}.`}
          </p>
          {items.map((d) => <Draft key={d.draft_id} draft={d} />)}
        </div>
      ) : (
        <Card title="Content drafts">
          <Empty>
            <p>No drafts yet. Each run writes up to three, for the top recommended questions, once a Gemini or Groq key is set.</p>
            <LatestProblem steps={['drafts', 'visibility']} />
          </Empty>
        </Card>
      )}
    </Load>
  )
}
