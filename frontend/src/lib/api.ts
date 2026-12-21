// Types mirror docs/API_CONTRACT.md (v2).
import { useCallback, useEffect, useState } from 'react'

export type Source = 'stackexchange' | 'youtube' | 'reddit'
export type Level = 'low' | 'medium' | 'high'
export type SourceStatus = {
  source: Source
  status: 'ok' | 'failed' | 'disabled' | 'not_configured'
  fetched: number
  inserted: number
  duplicates: number
  error: string | null
}
export type Run = {
  run_id: string
  trigger: 'schedule' | 'manual'
  status: 'running' | 'succeeded' | 'partial' | 'failed'
  started_at: string
  finished_at: string | null
  // Empty while a run is active, and incomplete if it crashed.
  counters: {
    sources?: SourceStatus[]
    question_groups?: number
    trust_insights?: number
    content_drafts?: number
    ai_answers?: Record<string, { ok: number; failed: number; skipped: number }>
  }
  errors: { step: string; message: string }[]
}
export type Signal = {
  id: string
  source: Source
  canonical_url: string
  question_text: string
  normalized_text: string
  published_at: string
  collected_at: string
  provenance: Record<string, unknown>
}
export type Intent = 'product_choice' | 'effectiveness' | 'cause' | 'how_to' | 'safety' | 'other'
export type Category = 'hair_fall' | 'hair_growth'
export type Question = {
  group_id: string
  canonical_question: string
  intent: Intent
  category: Category
  created_at: string
  mentions: number
  latest_at: string
  score: number
  rank: number
  content_recommended: boolean
  example_urls: string[]
}
export type ShareOfVoice = {
  run_id: string
  run_at: string
  model: string
  benchmark_version: number
  brand: string
  answers_mentioning: number
  answers_recommending: number
  total_questions: number
  failed_questions: number
}
export type VisibilityData = {
  share_of_voice: ShareOfVoice[]
  cited_sources: { source: string; answers_citing: number }[]
  benchmark: { question_id: string; question_text: string; version: number }[]
}
export type AiAnswer = {
  answer_id: string
  run_id: string
  model: string
  question_id: string
  question_text: string
  raw_answer: string | null
  status: 'ok' | 'failed'
  error: string | null
  latency_ms: number
  citations: { url: string; title: string | null }[]
  brand_mentions: { brand: string; mentioned: boolean; recommended: boolean; context: string | null }[]
  asked_at: string
}
export type ContentDraft = {
  draft_id: string
  question_group_id: string
  run_id: string
  format: 'faq' | 'blog_section' | 'comparison'
  title: string
  markdown: string
  evidence_links: string[]
  origin: 'ai' | 'edited'
  review_status: 'pending_review' | 'needs_changes' | 'approved' | 'rejected'
  created_at: string
}
export type TrustInsight = {
  insight_id: string
  run_id: string
  concern_category: string
  supporting_group_ids: string[]
  evidence_count: number
  evidence: Signal[]
  severity: Level
  confidence: Level
  suggested_action: string
  created_at: string
}
export type QuestionVisibility = {
  question_id: string
  question_text: string
  answers: number
  pilgrim_answers: number
  top_competitor: string | null
  top_competitor_answers: number
  related_posts: number
  content_priority: number
}
export type StrategyData = {
  reviewed_on: string
  window_days: number
  items: {
    id: string
    concern: string
    basis: 'observed' | 'hypothesis'
    confidence: Level
    priority: Level
    team: string
    consumer_posts: number | null
    evidence: { type: 'consumer_post' | 'brand_page' | 'ai_answer'; text: string; url: string | null }[]
    questions: QuestionVisibility[]
    explanation: string
    business_action: string
    content_action: string
    kpi: string
  }[]
  opportunities: QuestionVisibility[]
}
export type Overview = {
  signal_count: number
  question_group_count: number
  content_draft_count: number
  latest_run: Run | null
  pilgrim_visibility: ShareOfVoice[]
}
export type List<T> = { items: T[]; total: number }

// Set VITE_API_BASE_URL when the API has its own address. Leave it empty when both share one.
const BASE = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '')

async function request(path: string, signal: AbortSignal): Promise<Response> {
  let response: Response
  try {
    response = await fetch(`${BASE}/api${path}`, { signal: AbortSignal.any([signal, AbortSignal.timeout(60_000)]) })
  } catch (e) {
    if (e instanceof DOMException && e.name === 'TimeoutError') throw new Error('The server took too long to reply')
    throw new Error('The server cannot be reached')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(body?.error?.message ?? `The server replied with error ${response.status}`)
  }
  return response
}

async function get<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await request(path, signal)
  return response.json().catch(() => {
    throw new Error('The server sent an unexpected reply')
  })
}

export function saveFile(content: Blob, name: string) {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(content)
  link.download = name
  link.click()
  // Give the browser time to start the download first.
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000)
}

/** Fetching first means a server error is shown on the page instead of being saved as a file. */
export async function downloadExport(path: string, name: string) {
  const response = await request(path, new AbortController().signal)
  saveFile(await response.blob(), name)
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
        if (!controller.signal.aborted) setState({ key, error: e.message })
      })
    return () => controller.abort()
  }, [path, key])
  const retry = useCallback(() => setAttempt((n) => n + 1), [])
  // Ignore a result that belongs to a previous path.
  return state.key === key ? { data: state.data, error: state.error, retry } : { retry }
}

export const formatDate = (iso: string) =>
  new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
