<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import { reviewApi, type EvaluationReport, type ReviewMode, type ReviewRequest, type ReviewResult, type SourceKind, type TraceEvent } from './api-client'
import { allFocus, buildReviewRequest, filterFindings, summarizeFindings, type Finding, type ReviewFocus, type Severity } from './review-utils'

const stages = ['scope_planner', 'context_collector', 'correctness', 'security', 'maintainability', 'testing', 'verifier', 'reporter']
const tabs = ['Summary', 'Diff preview', 'Findings', 'Verifier rejected', 'Maintenance debt', 'Draft comments', 'Trace', 'Evaluation'] as const
type Tab = typeof tabs[number]
const sourceKind = ref<SourceKind>('local')
const localPath = ref('')
const githubUrl = ref('')
const baseRef = ref('')
const headRef = ref('')
const uncommitted = ref(true)
const mode = ref<ReviewMode>('changeset')
const activeTab = ref<Tab>('Summary')
const review = ref<ReviewResult | null>(null)
const progress = ref<TraceEvent[]>([])
const error = ref('')
const loading = ref(false)
const copyStatus = ref('')
const severity = ref<Severity | 'all'>('all')
const category = ref('all')
const minimumConfidence = ref(0)
const focusCategories = ref<ReviewFocus[]>([...allFocus])
const evaluation = ref<EvaluationReport | null>(null)
const evaluationLoading = ref(false)
const evaluationError = ref('')

watch(sourceKind, (kind) => {
  if (kind === 'github') mode.value = 'changeset'
})

const findings = computed(() => review.value?.findings ?? [])
const summary = computed(() => summarizeFindings(findings.value))
const categories = computed(() => [...new Set(findings.value.map((item) => item.category))].sort())
const visibleFindings = computed(() => filterFindings(findings.value, { severity: severity.value, category: category.value, minimumConfidence: minimumConfidence.value }))
const completedNodes = computed(() => new Set(progress.value.filter((event) => event.status === 'completed').map((event) => event.node)))
const activeNode = computed(() => [...progress.value].reverse().find((event) => event.status === 'in_progress')?.node)
const markdown = computed(() => {
  if (!review.value) return ''
  const comments = review.value.draft_comments ?? []
  if (comments.length) return comments.map((comment) => `### ${comment.path ?? 'review'}:${comment.line ?? 0}\n\n${comment.body}`).join('\n\n')
  return findings.value.map((finding) => `### [${finding.severity.toUpperCase()}] ${finding.title}\n\n${finding.path}:${finding.line}\n\n${finding.message}\n\nRecommendation: ${finding.recommendation ?? 'Review manually.'}`).join('\n\n')
})

function cleanError(message: unknown): string {
  return String(message).replace(/[\r\n]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 280) || 'The review could not be started.'
}

async function startReview() {
  error.value = ''
  copyStatus.value = ''
  const value = sourceKind.value === 'local' ? localPath.value.trim() : githubUrl.value.trim()
  if (!value) { error.value = sourceKind.value === 'local' ? 'Enter a local repository path.' : 'Enter a GitHub pull request URL.'; return }
  loading.value = true
  progress.value = []
  review.value = null
  try {
    const request = buildReviewRequest({ sourceKind: sourceKind.value, value, mode: mode.value, uncommitted: uncommitted.value, baseRef: baseRef.value, headRef: headRef.value, focusCategories: focusCategories.value }) as ReviewRequest
    if (sourceKind.value === 'local') await reviewApi.validateLocal(value)
    review.value = await reviewApi.streamReview(request, {
      onProgress: (event) => progress.value.push(event),
      onError: (message) => { error.value = cleanError(message) },
    })
    const [comments, trace] = await Promise.all([reviewApi.getDraftComments(review.value.id), reviewApi.getTrace(review.value.id)])
    review.value = { ...review.value, draft_comments: comments, trace: trace.events }
  } catch (reason) {
    error.value = cleanError(reason instanceof Error ? reason.message : reason)
  } finally { loading.value = false }
}

async function copyDraft() {
  try {
    if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(markdown.value)
    else {
      const area = document.createElement('textarea'); area.value = markdown.value; document.body.append(area); area.select()
      const copied = document.execCommand('copy'); area.remove()
      if (!copied) throw new Error('The browser did not grant clipboard access.')
    }
    copyStatus.value = 'Markdown copied.'
  } catch { copyStatus.value = 'Copy was blocked. Select the text and copy it manually.' }
}

async function runEvaluation() {
  evaluationLoading.value = true
  evaluationError.value = ''
  try { evaluation.value = await reviewApi.runEvaluation() }
  catch (reason) { evaluationError.value = cleanError(reason instanceof Error ? reason.message : reason) }
  finally { evaluationLoading.value = false }
}

function metric(value: number | null | undefined, suffix = ''): string { return value == null ? 'TODO' : `${typeof value === 'number' ? value.toFixed(value % 1 ? 2 : 0) : value}${suffix}` }
function findingEvidence(finding: Finding): string { return finding.evidence?.map((item) => `${item.path}:${item.line_start}\n${item.excerpt}`).join('\n\n') ?? 'No source excerpt was returned.' }
function onTabKeydown(event: KeyboardEvent, index: number) {
  if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
  event.preventDefault()
  const next = (index + (event.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length
  activeTab.value = tabs[next]
  document.getElementById(`review-tab-${next}`)?.focus()
}
</script>

<template>
  <main class="shell">
    <header class="masthead">
      <div><p class="eyebrow">Engineering review desk</p><h1>Code Review Agent</h1><p class="subtle">Evidence-led, copy-only review drafts for safe human follow-through.</p></div>
      <div class="status" :class="{ live: loading, error }" role="status">{{ loading ? 'Review in progress' : error ? 'Review needs attention' : review ? review.status : 'Ready for a review' }}</div>
    </header>

    <section class="source-panel" aria-labelledby="source-heading">
      <p class="eyebrow">01 / Scope</p><h2 id="source-heading">Choose review material</h2>
      <div class="source-choice" role="radiogroup" aria-label="Review source">
        <label><input v-model="sourceKind" type="radio" value="local"> Local Git</label>
        <label><input v-model="sourceKind" type="radio" value="github"> GitHub pull request</label>
      </div>
      <div class="form-grid">
        <label class="wide">{{ sourceKind === 'local' ? 'Repository path' : 'Pull request URL' }}
          <input v-if="sourceKind === 'local'" v-model="localPath" autocomplete="off" placeholder="E:\\projects\\service" aria-label="Local repository path">
          <input v-else v-model="githubUrl" type="url" placeholder="https://github.com/owner/repo/pull/42" aria-label="GitHub pull request URL">
        </label>
        <label>Review mode<select v-model="mode" aria-label="Review mode"><option value="changeset">Changeset</option><option v-if="sourceKind === 'local'" value="maintenance">Maintenance</option><option v-if="sourceKind === 'local'" value="combined">Combined</option></select></label>
        <label v-if="sourceKind === 'local'">Base ref<input v-model="baseRef" placeholder="main"></label>
        <label v-if="sourceKind === 'local'">Head ref<input v-model="headRef" placeholder="HEAD"></label>
        <label v-if="sourceKind === 'local'" class="check"><input v-model="uncommitted" type="checkbox"> Include uncommitted work</label>
        <fieldset class="wide focus-controls"><legend>Review focus</legend><label v-for="item in allFocus" :key="item" class="check"><input v-model="focusCategories" type="checkbox" :value="item"> {{ item }}</label></fieldset>
        <div class="actions"><button class="primary" :disabled="loading" @click="startReview">{{ loading ? 'Reviewing…' : 'Start review' }}</button></div>
      </div>
      <p v-if="error" class="error-box" role="alert">{{ error }}</p>
    </section>

    <section v-if="loading || progress.length" aria-label="Review progress"><p class="eyebrow">02 / Live progress</p><div class="timeline"><div v-for="stage in stages" :key="stage" class="stage" :class="{ done: completedNodes.has(stage), active: activeNode === stage }">{{ stage.replace('_', ' ') }}</div></div></section>

    <template v-if="review">
      <section class="metrics" aria-label="Review dashboard">
        <article class="metric"><strong>{{ summary.total }}</strong><span>accepted findings</span></article>
        <article class="metric"><strong>{{ review.reviewed_file_count ?? summary.files }}</strong><span>reviewed files</span></article>
        <article class="metric"><strong>{{ review.diff_line_count ?? summary.changedLines }}</strong><span>diff lines</span></article>
        <article class="metric"><strong>{{ review.risk_files?.length ?? 0 }}</strong><span>high-risk files<br><small>{{ review.risk_files?.join(', ') || 'None' }}</small></span></article>
        <article class="metric"><strong>{{ summary.severityCounts.critical + summary.severityCounts.high }}</strong><span>critical / high findings</span></article>
        <article class="metric"><strong>{{ metric(review.metrics?.mean_latency_ms, ' ms') }}</strong><span>latency · {{ metric(review.metrics?.token_use, ' tokens') }} · {{ metric(review.metrics?.cny_estimate, ' CNY') }}</span></article>
      </section>

      <nav class="tabs" role="tablist" aria-label="Review views"><button v-for="(tab, index) in tabs" :id="`review-tab-${index}`" :key="tab" class="tab" role="tab" :aria-controls="`review-panel-${index}`" :tabindex="activeTab === tab ? 0 : -1" :aria-selected="activeTab === tab" @keydown="onTabKeydown($event, index)" @click="activeTab = tab">{{ tab }}</button></nav>
      <section :id="`review-panel-${tabs.indexOf(activeTab)}`" class="view" role="tabpanel" :aria-labelledby="`review-tab-${tabs.indexOf(activeTab)}`">
        <div v-if="activeTab === 'Summary'"><h2>{{ review.repository }}</h2><p>{{ review.summary || 'The review completed without a narrative summary.' }}</p><div class="detail-grid"><p v-for="(count, label) in summary.severityCounts" :key="label"><strong>{{ label }}</strong><br>{{ count }} finding(s)</p></div></div>
        <div v-else-if="activeTab === 'Diff preview'"><h2>Changed files</h2><article v-for="file in review.diff_preview?.files ?? []" :key="file.path" class="finding-card"><strong>{{ file.path }}</strong><pre class="evidence">{{ file.patch || 'No textual patch was returned for this file.' }}</pre></article><p v-if="review.diff_preview?.truncated" class="muted">Preview was bounded to keep the workbench responsive.</p><p v-if="!(review.diff_preview?.files.length)" class="empty">No changed files are available for preview.</p></div>
        <div v-else-if="activeTab === 'Findings'" class="finding-layout"><aside class="filters"><h2>Filters</h2><label>Severity<select v-model="severity"><option value="all">All severities</option><option v-for="level in ['critical','high','medium','low','info']" :key="level" :value="level">{{ level }}</option></select></label><label>Category<select v-model="category"><option value="all">All categories</option><option v-for="item in categories" :key="item" :value="item">{{ item }}</option></select></label><label>Minimum confidence <input v-model.number="minimumConfidence" min="0" max="1" step="0.05" type="range"><span>{{ Math.round(minimumConfidence * 100) }}%</span></label></aside><div><article v-for="finding in visibleFindings" :key="`${finding.rule_id}-${finding.path}-${finding.line}`" class="finding-card" :class="`severity-${finding.severity}`"><div class="card-head"><div><span class="badge">{{ finding.severity }}</span><h3>{{ finding.title }}</h3></div><span class="location">{{ finding.path }}:{{ finding.line }}</span></div><p>{{ finding.message }}</p><pre class="evidence">{{ findingEvidence(finding) }}</pre><div class="detail-grid"><p><strong>Impact</strong><br>{{ finding.impact || 'TODO' }}</p><p><strong>Recommendation</strong><br>{{ finding.recommendation || 'TODO' }}</p><p><strong>Detector / rule</strong><br>{{ finding.detector || 'unknown' }} · {{ finding.rule_id || 'TODO' }}</p><p><strong>Confidence</strong><br>{{ Math.round(finding.confidence * 100) }}% · {{ finding.changed_line ? 'Changed line' : 'Context line' }}</p></div><pre v-if="finding.patch_preview" class="evidence">{{ finding.patch_preview }}</pre></article><p v-if="!visibleFindings.length" class="empty">No findings match these filters.</p></div></div>
        <div v-else-if="activeTab === 'Verifier rejected'"><h2>Rejected candidates</h2><article v-for="item in review.rejected ?? []" :key="`${item.finding.rule_id}-${item.finding.path}-${item.reason}`" class="finding-card"><strong>{{ item.finding.title }}</strong><p>{{ item.reason }}</p></article><p v-if="!(review.rejected?.length)" class="empty">The verifier did not reject any candidates.</p></div>
        <div v-else-if="activeTab === 'Maintenance debt'"><h2>Maintenance debt</h2><p>{{ review.maintenance_debt ?? 0 }} maintainability finding(s) were accepted.</p><article v-for="finding in findings.filter(item => item.category === 'maintainability')" :key="finding.rule_id + finding.path" class="finding-card"><strong>{{ finding.title }}</strong><p>{{ finding.recommendation }}</p></article></div>
        <div v-else-if="activeTab === 'Draft comments'"><h2>Copy-only Markdown draft</h2><p class="muted">This workspace never publishes comments or applies source changes.</p><textarea class="markdown" readonly :value="markdown" aria-label="Markdown review draft"></textarea><button class="secondary" @click="copyDraft">Copy Markdown</button><span class="copy-status" role="status">{{ copyStatus }}</span></div>
        <div v-else-if="activeTab === 'Trace'"><h2>Workflow trace</h2><ol class="trace"><li v-for="event in review.trace ?? progress" :key="`${event.sequence}-${event.node}`"><strong>{{ event.node ?? 'stream' }}</strong> — {{ event.status ?? 'received' }} <span class="muted">{{ event.next_node ? `→ ${event.next_node}` : '' }}</span></li></ol></div>
        <div v-else><h2>Labeled offline evaluation</h2><p class="muted">Quality metrics require independent labels and are never inferred from this review.</p><button class="secondary" :disabled="evaluationLoading" @click="runEvaluation">{{ evaluationLoading ? 'Running evaluation…' : 'Run labeled evaluation' }}</button><p v-if="evaluationError" class="error-box" role="alert">{{ evaluationError }}</p><template v-if="evaluation"><p><strong>{{ evaluation.case_count }} cases · {{ evaluation.task_success ? 'thresholds met' : 'thresholds not met' }}</strong></p><div class="detail-grid"><p v-for="(value, label) in evaluation.metrics" :key="label"><strong>{{ label }}</strong><br>{{ metric(value) }}</p></div></template><p v-else-if="!evaluationLoading" class="empty">Run the fixed evaluation suite to load independently labeled metrics.</p></div>
      </section>
    </template>
    <section v-else-if="!loading" class="view empty"><h2>Start with a bounded source</h2><p>Choose a local repository or GitHub pull request, then select the review scope.</p></section>
  </main>
</template>
