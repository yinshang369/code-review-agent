import { createSseChunkParser, type Finding, type ReviewFocus, type Severity } from './review-utils'

export type ReviewMode = 'changeset' | 'maintenance' | 'combined'
export type SourceKind = 'local' | 'github'
export type ReviewStatus = 'pending' | 'in_progress' | 'completed' | 'failed'

export interface ReviewRequest {
  source: { kind: SourceKind; path?: string; url?: string }
  mode: ReviewMode
  base_ref?: string
  head_ref?: string
  uncommitted?: boolean
  focus_categories: ReviewFocus[]
}

export interface TraceEvent {
  sequence?: number
  node?: string
  status?: string
  timestamp?: string
  metadata?: Record<string, unknown>
  next_node?: string
}

export interface DraftComment {
  id?: number
  body: string
  path?: string
  line?: number
  rule_id?: string
}

export interface ReviewResult {
  id: number
  status: ReviewStatus
  repository: string
  mode: ReviewMode
  summary?: string
  severity_counts?: Partial<Record<Severity, number>>
  risk_counts?: Record<string, number>
  maintenance_debt?: number
  reviewed_file_count?: number
  diff_line_count?: number
  risk_files?: string[]
  diff_preview?: { files: { path: string; patch: string }[]; truncated: boolean }
  findings: Finding[]
  rejected?: { finding: Finding; reason: string }[]
  draft_comments?: DraftComment[]
  metrics?: Record<string, number | null>
  trace?: TraceEvent[]
  error?: string
}

export interface StreamHandlers {
  onProgress: (event: TraceEvent) => void
  onError: (message: string) => void
}

export interface EvaluationReport {
  case_count: number
  labels: string[]
  cases: Record<string, unknown>[]
  metrics: Record<string, number | null>
  task_success: boolean
}

function errorMessage(value: unknown): string {
  if (typeof value === 'string') return value
  if (value && typeof value === 'object') {
    const detail = (value as Record<string, unknown>).detail
    if (typeof detail === 'string') return detail
    const error = (value as Record<string, unknown>).error
    if (typeof error === 'string') return error
  }
  return 'The review service could not complete this request.'
}

async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(path, { ...init, headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) } })
  if (!response.ok) {
    let body: unknown = null
    try { body = await response.json() } catch { body = await response.text() }
    throw new Error(errorMessage(body))
  }
  return response
}

export const reviewApi = {
  async runEvaluation(): Promise<EvaluationReport> {
    return (await apiFetch('/evaluations', { method: 'POST' })).json()
  },

  async validateLocal(path: string): Promise<{ valid: boolean; repository: string; file_count: number }> {
    return (await apiFetch('/repositories/local/validate', { method: 'POST', body: JSON.stringify({ path }) })).json()
  },

  async getReview(reviewId: number): Promise<ReviewResult> {
    return (await apiFetch(`/reviews/${reviewId}`)).json()
  },

  async getDraftComments(reviewId: number): Promise<DraftComment[]> {
    return (await apiFetch(`/reviews/${reviewId}/draft-comments`)).json()
  },

  async getTrace(reviewId: number): Promise<{ events: TraceEvent[] }> {
    return (await apiFetch(`/reviews/${reviewId}/trace`)).json()
  },

  async streamReview(request: ReviewRequest, handlers: StreamHandlers): Promise<ReviewResult> {
    const response = await apiFetch('/reviews/stream', { method: 'POST', body: JSON.stringify(request) })
    if (!response.body) throw new Error('The review service did not provide a stream.')
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    const parser = createSseChunkParser()
    let terminal: ReviewResult | undefined
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      const frames = parser.push(decoder.decode(value, { stream: true }))
      for (const frame of frames) {
        if (frame.event === 'progress') handlers.onProgress(frame.data as TraceEvent)
        if (frame.event === 'error') handlers.onError(errorMessage(frame.data))
        if (frame.event === 'result') terminal = frame.data as unknown as ReviewResult
      }
    }
    for (const frame of parser.push(decoder.decode())) {
      if (frame.event === 'progress') handlers.onProgress(frame.data as TraceEvent)
      if (frame.event === 'error') handlers.onError(errorMessage(frame.data))
      if (frame.event === 'result') terminal = frame.data as unknown as ReviewResult
    }
    if (!terminal) throw new Error('The review stream ended before a final result was sent.')
    if (terminal.status === 'failed') throw new Error(terminal.error ?? 'Review failed.')
    return this.getReview(terminal.id)
  },
}
