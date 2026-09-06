import { afterEach, describe, expect, it, vi } from 'vitest'
import { reviewApi } from './api-client'

import {
  filterFindings,
  createSseChunkParser,
  normalizeFocus,
  parseSseChunks,
  summarizeFindings,
  buildReviewRequest,
  type Finding,
} from './review-utils'

const findings: Finding[] = [
  {
    title: 'Unsafe query',
    message: 'Untrusted input reaches the query.',
    severity: 'high',
    category: 'security',
    confidence: 0.92,
    path: 'src/query.py',
    line: 18,
    changed_line: true,
  },
  {
    title: 'No test',
    message: 'The condition is not covered.',
    severity: 'medium',
    category: 'testing',
    confidence: 0.61,
    path: 'tests/test_query.py',
    line: 7,
    changed_line: false,
  },
]

describe('summarizeFindings', () => {
  it('counts findings, reviewed files, changed lines, and each severity', () => {
    expect(summarizeFindings(findings)).toEqual({
      total: 2,
      files: 2,
      changedLines: 1,
      severityCounts: { critical: 0, high: 1, medium: 1, low: 0, info: 0 },
    })
  })
})

describe('filterFindings', () => {
  it('keeps only findings matching all selected filters', () => {
    expect(filterFindings(findings, {
      severity: 'high',
      category: 'security',
      minimumConfidence: 0.8,
    })).toEqual([findings[0]])
  })
})

describe('normalizeFocus', () => {
  it('keeps supported focus areas and restores every area when none is selected', () => {
    expect(normalizeFocus(['security', 'unknown'])).toEqual(['security'])
    expect(normalizeFocus([])).toEqual(['correctness', 'security', 'maintainability', 'testing'])
  })
})

describe('parseSseChunks', () => {
  it('buffers split frames and returns backend error frames', () => {
    const frames = parseSseChunks([
      'event: progress\ndata: {"sequence":1,"status":"in_progress"}\n\n' +
        'event: error\ndata: {"detail":"',
      'repository unavailable"}\n\n',
    ])

    expect(frames).toEqual([
      { event: 'progress', data: { sequence: 1, status: 'in_progress' } },
      { event: 'error', data: { detail: 'repository unavailable' } },
    ])
  })
})

describe('createSseChunkParser', () => {
  it('emits a completed frame exactly once as chunks arrive', () => {
    const parser = createSseChunkParser()
    expect(parser.push('event: progress\ndata: {"sequence":1')).toEqual([])
    expect(parser.push('}\n\n')).toEqual([
      { event: 'progress', data: { sequence: 1 } },
    ])
    expect(parser.push('')).toEqual([])
  })
})

describe('reviewApi.runEvaluation', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('loads labeled evaluation output from the dedicated endpoint', async () => {
    const report = { case_count: 21, labels: ['python-security'], cases: [], metrics: { literal_precision: 0.8 }, task_success: false }
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify(report), { status: 200 }))
    vi.stubGlobal('fetch', fetch)

    await expect(reviewApi.runEvaluation()).resolves.toEqual(report)
    expect(fetch).toHaveBeenCalledWith('/evaluations', expect.objectContaining({ method: 'POST' }))
  })
})

describe('buildReviewRequest', () => {
  it('omits refs for a local working-tree review', () => {
    expect(buildReviewRequest({ sourceKind: 'local', value: 'E:/repo', mode: 'changeset', uncommitted: true, baseRef: 'main', headRef: 'HEAD', focusCategories: ['security'] })).toEqual({
      source: { kind: 'local', path: 'E:/repo' }, mode: 'changeset', uncommitted: true, focus_categories: ['security'],
    })
  })

  it('requires both refs for local history and changeset for GitHub', () => {
    expect(() => buildReviewRequest({ sourceKind: 'local', value: 'E:/repo', mode: 'changeset', uncommitted: false, baseRef: 'main', headRef: '', focusCategories: [] })).toThrow(/Base and head/)
    expect(() => buildReviewRequest({ sourceKind: 'github', value: 'https://github.com/a/b/pull/1', mode: 'combined', uncommitted: false, baseRef: '', headRef: '', focusCategories: [] })).toThrow(/changeset/)
  })
})
