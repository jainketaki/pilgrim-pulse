// Types mirror docs/API_CONTRACT.md.
import { useCallback, useEffect, useState } from 'react'

export type Source = 'stackexchange' | 'youtube' | 'reddit'
export type SourceStatus = {
  source: Source
  status: 'ok' | 'failed' | 'disabled' | 'not_configured'
  fetched: number
  inserted: number
  duplicates: number
  error: string | null
}
export type Run = {
  id: string
  trigger: 'schedule' | 'manual'
  status: 'running' | 'succeeded' | 'partial' | 'failed'
  started_at: string
  finished_at: string | null
  sources: SourceStatus[]
  error: string | null
}
export type Signal = { id: string; source: Source; url: string; excerpt: string; posted_at: string; collected_at: string }
export type QuestionGroup = {
  id: string
  question: string
  theme: string | null
  mentions: number
  latest_date: string
  score: number
  example_urls: string[]
  content_recommended: boolean
  recommendation_reason: string | null
}
export type ShareOfVoiceRow = {
  run_id: string
  run_date: string
  model: string
  benchmark_version: string
  brand: string
  answers_mentioning: number
  total_questions: number
  failed_questions: number
}
export type AiAnswer = {
  id: string
  run_id: string
  model: string
  question: string
  answer: string | null
  brands_mentioned: string[]
  cited_urls: string[]
  status: 'ok' | 'failed'
  asked_at: string
}
export type Citation = { domain: string; answers_citing: number; is_brand_site: boolean }
export type ContentDraft = {
  id: string
  group_id: string
  format: 'faq' | 'blog_section' | 'comparison'
  title: string
  markdown: string
  source_urls: string[]
  claims_check: 'passed' | 'needs_review'
  created_at: string
}
export type TrustInsight = {
  theme: string
  signal_count: number
  evidence_status: 'none' | 'weak' | 'supported'
  recommendation: string | null
  signals: Signal[]
}
export type Overview = {
  latest_run: Run | null
  signal_count: number
  group_count: number
  draft_count: number
  pilgrim_share: ShareOfVoiceRow[]
  sources: SourceStatus[]
}
export type List<T> = { items: T[]; total: number }

// Empty in production, where the API and the dashboard share one address.
const BASE = import.meta.env.VITE_API_BASE_URL ?? ''
export const apiUrl = (path: string) => `${BASE}/api/v1${path}`

async function get<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(apiUrl(path), { signal: AbortSignal.any([signal, AbortSignal.timeout(60_000)]) })
  const body = await response.json().catch(() => null)
  if (!response.ok || body === null) throw new Error(body?.error?.message ?? `Request failed (${response.status})`)
  return body as T
}

export type Loadable<T> = { data?: T; error?: string; retry: () => void }

export function useApi<T>(path: string): Loadable<T> {
  const [attempt, setAttempt] = useState(0)
  const [state, setState] = useState<{ key?: string; data?: T; error?: string }>({})
  const key = `${path}#${attempt}`
  useEffect(() => {
    const controller = new AbortController()
    get<T>(path, controller.signal)
      .then((data) => setState({ key, data }))
      .catch((e: Error) => {
        if (!controller.signal.aborted)
          setState({ key, error: e.name === 'TimeoutError' ? 'The server took too long to reply' : e.message })
      })
    return () => controller.abort()
  }, [path, key])
  const retry = useCallback(() => setAttempt((n) => n + 1), [])
  // Ignore a result that belongs to a previous path.
  return state.key === key ? { data: state.data, error: state.error, retry } : { retry }
}

export const formatDate = (iso: string) =>
  new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
