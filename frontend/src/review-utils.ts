export type Severity = 'critical' | 'high' | 'medium' | 'low' | 'info'
export type ReviewFocus = 'correctness' | 'security' | 'maintainability' | 'testing'
export const allFocus: ReviewFocus[] = ['correctness', 'security', 'maintainability', 'testing']

export interface Finding {
  title: string
  message: string
  severity: Severity
  category: string
  confidence: number
  path: string
  line: number
  changed_line: boolean
  impact?: string
  recommendation?: string
  detector?: string
  rule_id?: string
  patch_preview?: string | null
  evidence?: { path: string; line_start: number; line_end: number; excerpt: string }[]
}

export interface FindingFilters {
  severity: Severity | 'all'
  category: string
  minimumConfidence: number
}

export interface FindingSummary {
  total: number
  files: number
  changedLines: number
  severityCounts: Record<Severity, number>
}

export interface SseFrame {
  event: string
  data: Record<string, unknown>
}

export interface SseChunkParser {
  push(chunk: string): SseFrame[]
}

const severities: Severity[] = ['critical', 'high', 'medium', 'low', 'info']

export function summarizeFindings(findings: Finding[]): FindingSummary {
  const severityCounts: Record<Severity, number> = { critical: 0, high: 0, medium: 0, low: 0, info: 0 }
  const paths = new Set<string>()
  let changedLines = 0
  for (const finding of findings) {
    severityCounts[finding.severity] += 1
    paths.add(finding.path)
    if (finding.changed_line) changedLines += 1
  }
  return { total: findings.length, files: paths.size, changedLines, severityCounts }
}

export function filterFindings(findings: Finding[], filters: FindingFilters): Finding[] {
  return findings.filter((finding) =>
    (filters.severity === 'all' || finding.severity === filters.severity)
    && (filters.category === 'all' || finding.category === filters.category)
    && finding.confidence >= filters.minimumConfidence,
  )
}

export function normalizeFocus(values: string[]): ReviewFocus[] {
  const selected = allFocus.filter((item) => values.includes(item))
  return selected.length ? selected : [...allFocus]
}

export interface ReviewRequestInput {
  sourceKind: 'local' | 'github'
  value: string
  mode: 'changeset' | 'maintenance' | 'combined'
  uncommitted: boolean
  baseRef: string
  headRef: string
  focusCategories: string[]
}

export function buildReviewRequest(input: ReviewRequestInput) {
  const focus = normalizeFocus(input.focusCategories)
  if (input.sourceKind === 'github') {
    if (input.mode !== 'changeset') throw new Error('GitHub pull requests support changeset mode only.')
    return {
      source: { kind: 'github' as const, url: input.value },
      mode: 'changeset' as const,
      focus_categories: focus,
    }
  }
  if (input.uncommitted) {
    return {
      source: { kind: 'local' as const, path: input.value },
      mode: input.mode,
      uncommitted: true,
      focus_categories: focus,
    }
  }
  const base = input.baseRef.trim()
  const head = input.headRef.trim()
  if (!base || !head) throw new Error('Base and head refs are required for historical reviews.')
  return {
    source: { kind: 'local' as const, path: input.value },
    mode: input.mode,
    base_ref: base,
    head_ref: head,
    uncommitted: false,
    focus_categories: focus,
  }
}

/** Decode complete SSE frames from arbitrary network chunks. */
export function parseSseChunks(chunks: string[]): SseFrame[] {
  const parser = createSseChunkParser()
  return chunks.flatMap((chunk) => parser.push(chunk))
}

export function createSseChunkParser(): SseChunkParser {
  let buffer = ''
  return {
    push(chunk: string): SseFrame[] {
      const frames: SseFrame[] = []
      buffer += chunk
      const parts = buffer.split(/\r?\n\r?\n/)
      buffer = parts.pop() ?? ''
      for (const part of parts) {
        const event = part.match(/^event:\s*(.+)$/m)?.[1]?.trim() ?? 'message'
        const dataLine = part.match(/^data:\s*(.+)$/m)?.[1]
        if (!dataLine) continue
        try {
          const data: unknown = JSON.parse(dataLine)
          if (data && typeof data === 'object' && !Array.isArray(data)) frames.push({ event, data: data as Record<string, unknown> })
        } catch {
          frames.push({ event: 'error', data: { detail: 'The review service returned an unreadable progress event.' } })
        }
      }
      return frames
    },
  }
}

export function isSeverity(value: string): value is Severity {
  return severities.includes(value as Severity)
}
