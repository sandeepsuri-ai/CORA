import { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle, ArrowLeft, ArrowRight, Check, CheckCircle2, CircleDollarSign,
  GitBranch, Pause, Play, RefreshCw, RotateCcw, ShieldCheck, Sparkles, Timer,
  XCircle, Zap,
} from 'lucide-react'
import type { RunResult } from './api/types'
import './JudgeDemo.css'
import './JudgeDemo.polish.css'

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api/v1'
const JUDGE_BENCHMARK_REQUEST = {
  dataset_id: 'cora-v1', split: 'evaluation',
  strategies: ['large_only', 'small_only', 'static', 'cora'],
}
const ACTS = ['Problem', 'Decision', 'Evidence', 'Trust', 'Impact']

type Benchmark = {
  benchmark_id: string
  dataset_id: string
  demo_data: boolean
  evidence_type: string
  dataset_split: string
  dataset_version: string
  dataset_frozen_at: string
  fixture_count: number
  methodology: string
  metrics: {
    primary_metric: { value: number; quality_retention: number }
    cost_per_verified_success_usd: number
    added_routing_latency_ms: number
    loss_cases: { fixture_id: string; cost_delta_usd: number; attempts: string[] }[]
    direct_large_cases: string[]
  }
  results: { strategy: string; label: string; success_rate: number; average_quality: number; total_estimated_cost_usd: number }[]
}

type QualityGuard = {
  status: string
  fallback_used: boolean
  candidate_quality: number
  required_floor: number
  floor_met: boolean
  candidate_cost_usd: number
  fallback_cost_usd: number
  candidate_model_path: string[]
  fallback_model_path: string[]
  metric_provenance: string
}

type SupersetItem = {
  strategy: string
  fixture_id: string
  task_type: string
  passed: boolean
  estimated_cost_usd: number
  attempts: string[]
  tokens: number
  recovery_actions: { action: string; attribution?: string; reason: string }[]
  cost_breakdown: Record<string, number>
  metric_source: string
  quality_guard?: QualityGuard
}

type SupersetEvidence = {
  artifact_id: string
  artifact_version: string
  evidence_type: string
  metric_provenance: string
  dataset: { id: string; version: string; frozen_at: string; fixture_count: number }
  items: SupersetItem[]
  limitations: string[]
  metrics: {
    claimable_full_cora_vs_large_original_savings: number | null
    full_cora_vs_large_original_savings: number
    primary_cost_per_verified_success: { full_cora_usd: number; large_original_usd: number; metric_provenance: string }
    token_changes: { delta: number; full_cora_total: number; large_original_total: number; optimized_context_tokens_saved: number; metric_provenance: string }
    quality_guard: {
      status: string
      fallback_count: number
      fallback_cost_usd: number
      candidate_cost_usd: number
      refused_optimization_count: number
      metric_provenance: string
    }
    quality_regression_gate: {
      claim_suppressed: boolean
      status: string
      observed_maximum_fixture_quality_regression: number
      maximum_fixture_quality_regression: number
      metric_provenance: string
    }
  }
}

type RoutingEvidence = {
  model_version: string
  production_router: boolean
  deployment?: { experimental?: boolean }
  limitations: string[]
}

type PlaybackState = 'idle' | 'loading' | 'playing' | 'paused' | 'complete' | 'error'
type RouteKey = 'routine' | 'escalation'
type DecisionStage = { key: string; label: string; plain: string; detail: string; observed: boolean; caution: boolean }

async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { headers: { 'Content-Type': 'application/json' }, ...options })
  if (!response.ok) throw new Error(`Request failed (${response.status})`)
  return response.json() as Promise<T>
}

function money(value = 0) { return value >= 0.01 ? `$${value.toFixed(3)}` : `$${value.toFixed(6)}` }
function percent(value = 0) { return `${value.toFixed(1)}%` }
function words(value: string) { return value.replaceAll('_', ' ').toLowerCase() }
function evidenceLabel(value?: string) {
  if (!value) return 'Source not reported'
  if (value.includes('simulated')) return 'Simulated demo estimate'
  if (value === 'measured_local') return 'Measured locally'
  if (value.includes('provider')) return 'Provider reported or estimated'
  return words(value)
}
function traceDetails(trace: RunResult | null, states: string[]) {
  return trace?.trace.filter(event => states.includes(event.state)) ?? []
}

function decisionStages(trace: RunResult | null): DecisionStage[] {
  const makeStage = (key: string, label: string, plain: string, states: string[], fallback: string): DecisionStage => {
    const events = traceDetails(trace, states)
    return {
      key, label, plain,
      detail: events.map(event => event.detail).join(' ') || fallback,
      observed: events.length > 0,
      caution: events.some(event => ['ESCALATING', 'RECOVERING', 'FAILED', 'REVIEW_REQUIRED'].includes(event.state)),
    }
  }
  const expectedCost = trace?.execution_plan
    ? `${money(trace.execution_plan.expected_total_cost_usd)} expected total; ${money(trace.execution_plan.expected_cost_per_verified_success_usd)} per expected verified result.`
    : 'The API did not report an expected-cost plan.'
  const escalationEvents = traceDetails(trace, ['ESCALATING', 'RECOVERING'])
  const escalated = Boolean(trace && (escalationEvents.length || trace.recovery_actions.length || trace.attempts.length > 1))
  const escalationDetail = escalationEvents.map(event => event.detail).join(' ')
    || trace?.recovery_actions.map(action => action.reason).join(' ')
    || (trace ? 'No escalation was needed; the first attempted route passed its checks.' : 'Run the proof to observe escalation decisions.')
  return [
    makeStage('understand', 'Understand', 'Identify the job and risk', ['RECEIVED', 'PROFILED'], 'Run the proof to inspect the request profile.'),
    makeStage('protect', 'Protect', 'Apply policy before cost', ['CONTENT_INSPECTED'], 'No content-inspection event was reported.'),
    makeStage('compress', 'Compress', 'Remove safe repetition', ['OPTIMIZATION_PLANNED', 'CONTEXT_OPTIMIZED'], trace?.context_optimization?.skip_reason ?? 'No optimization event was reported.'),
    makeStage('plans', 'Build plans', 'Compare allowed routes', ['MODELS_FILTERED', 'EXECUTION_PLANNED'], trace?.execution_plan?.explanations.join(' ') ?? 'No execution plan was reported.'),
    { key: 'expected-cost', label: 'Expected cost', plain: 'Price plans before running', detail: expectedCost, observed: Boolean(trace?.execution_plan), caution: false },
    makeStage('select', 'Select', 'Choose the best allowed plan', ['MODEL_SELECTED'], trace?.routing_explanation ?? 'No model-selection event was reported.'),
    makeStage('execute', 'Execute', 'Call the selected model', ['GENERATING'], trace ? `${trace.attempts.length} provider attempt${trace.attempts.length === 1 ? '' : 's'} recorded.` : 'Run the proof to execute a route.'),
    makeStage('verify', 'Verify', 'Test the answer before return', ['VERIFYING', 'PASSED', 'COMPLETED', 'FAILED', 'REVIEW_REQUIRED'], trace ? `Final state: ${words(trace.status)} at ${percent(trace.quality_score * 100)} evaluated quality.` : 'Run the proof to see verification.'),
    { key: 'escalate', label: 'Escalate', plain: 'Recover when a check fails', detail: escalationDetail, observed: escalated, caution: escalated },
  ]
}

export default function JudgeDemo() {
  const [activeAct, setActiveAct] = useState(0)
  const [benchmark, setBenchmark] = useState<Benchmark | null>(null)
  const [superset, setSuperset] = useState<SupersetEvidence | null>(null)
  const [routingEvidence, setRoutingEvidence] = useState<RoutingEvidence | null>(null)
  const [routineTrace, setRoutineTrace] = useState<RunResult | null>(null)
  const [escalationTrace, setEscalationTrace] = useState<RunResult | null>(null)
  const [selectedRoute, setSelectedRoute] = useState<RouteKey>('escalation')
  const [playback, setPlayback] = useState<PlaybackState>('idle')
  const [stageIndex, setStageIndex] = useState(0)
  const [proofRuns, setProofRuns] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([])
  const abortRef = useRef<AbortController | null>(null)
  const selectedTrace = selectedRoute === 'routine' ? routineTrace : escalationTrace
  const stages = decisionStages(selectedTrace)
  const guardFallbacks = superset?.items.filter(item => item.strategy === 'full_cora' && item.quality_guard?.fallback_used) ?? []
  const qualityGate = superset?.metrics.quality_regression_gate
  const claimValue = superset?.metrics.claimable_full_cora_vs_large_original_savings
  const claimEligible = claimValue != null && qualityGate?.claim_suppressed === false

  const loadEvidence = async () => {
    setError(null)
    try {
      const [nextBenchmark, nextSuperset, nextRouting] = await Promise.all([
        api<Benchmark>('/benchmark/run', { method: 'POST', body: JSON.stringify(JUDGE_BENCHMARK_REQUEST) }),
        api<SupersetEvidence>('/evidence/superset'),
        api<RoutingEvidence>('/evidence/routing'),
      ])
      setBenchmark(nextBenchmark)
      setSuperset(nextSuperset)
      setRoutingEvidence(nextRouting)
    } catch { setError('Evidence could not be loaded. Check the CORA API, then retry.') }
  }

  useEffect(() => {
    const loadInitialEvidence = async () => {
      try {
        const [nextBenchmark, nextSuperset, nextRouting] = await Promise.all([
          api<Benchmark>('/benchmark/run', { method: 'POST', body: JSON.stringify(JUDGE_BENCHMARK_REQUEST) }),
          api<SupersetEvidence>('/evidence/superset'),
          api<RoutingEvidence>('/evidence/routing'),
        ])
        setBenchmark(nextBenchmark)
        setSuperset(nextSuperset)
        setRoutingEvidence(nextRouting)
      } catch { setError('Evidence could not be loaded. Check the CORA API, then retry.') }
    }
    void loadInitialEvidence()
  }, [])
  useEffect(() => {
    if (playback !== 'playing') return
    const timer = window.setTimeout(() => {
      if (stageIndex >= stages.length - 1) setPlayback('complete')
      else setStageIndex(index => index + 1)
    }, 520)
    return () => window.clearTimeout(timer)
  }, [playback, stageIndex, stages.length])
  useEffect(() => () => abortRef.current?.abort(), [])

  const selectAct = (index: number, focus = false) => {
    const bounded = Math.max(0, Math.min(ACTS.length - 1, index))
    setActiveAct(bounded)
    if (focus) window.requestAnimationFrame(() => tabRefs.current[bounded]?.focus())
  }

  const runProof = async () => {
    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller
    setError(null); setPlayback('loading'); setStageIndex(0); setActiveAct(1); setSelectedRoute('escalation')
    try {
      const [nextBenchmark, nextRoutine, nextEscalation] = await Promise.all([
        api<Benchmark>('/benchmark/run', { method: 'POST', body: JSON.stringify(JUDGE_BENCHMARK_REQUEST), signal: controller.signal }),
        api<RunResult>('/agent/run', {
          method: 'POST', signal: controller.signal,
          body: JSON.stringify({
            fixture_id: 'cls-eval-1', prompt: 'Classify this support ticket: My invoice contains a duplicate charge.',
            task_type: 'classification', expected_answer: { label: 'billing', confidence: 0.96 },
            retention_mode: 'metadata_only', compare_baseline: true, constraints: { quality_threshold: 1 },
          }),
        }),
        api<RunResult>('/agent/run', {
          method: 'POST', signal: controller.signal,
          body: JSON.stringify({
            fixture_id: 'rsn-eval-1', prompt: 'Calculate: a budget of 1200 is reduced by 15 percent. What remains?',
            task_type: 'complex_reasoning', expected_answer: 1020,
            retention_mode: 'metadata_only', compare_baseline: true, constraints: { quality_threshold: 1 },
          }),
        }),
      ])
      if (controller.signal.aborted) return
      setBenchmark(nextBenchmark); setRoutineTrace(nextRoutine); setEscalationTrace(nextEscalation)
      setProofRuns(count => count + 1); setPlayback('playing')
    } catch (reason) {
      if (reason instanceof DOMException && reason.name === 'AbortError') return
      setPlayback('error'); setError('The proof stopped before evidence was complete. Retry keeps the same frozen fixtures.')
    }
  }

  const reset = () => {
    abortRef.current?.abort(); setRoutineTrace(null); setEscalationTrace(null); setPlayback('idle')
    setStageIndex(0); setProofRuns(0); setError(null); setSelectedRoute('escalation'); selectAct(0, true)
  }
  const stepStage = (direction: -1 | 1) => {
    setPlayback('paused'); setStageIndex(index => Math.max(0, Math.min(stages.length - 1, index + direction)))
  }
  const onTabsKeyDown = (event: React.KeyboardEvent) => {
    if (event.key === 'ArrowRight') selectAct((activeAct + 1) % ACTS.length, true)
    else if (event.key === 'ArrowLeft') selectAct((activeAct - 1 + ACTS.length) % ACTS.length, true)
    else if (event.key === 'Home') selectAct(0, true)
    else if (event.key === 'End') selectAct(ACTS.length - 1, true)
    else return
    event.preventDefault()
  }
  const statusMessage = playback === 'loading' ? 'Running two frozen fixtures and collecting actual trace events.'
    : playback === 'playing' ? `Playing decision stage ${stageIndex + 1} of ${stages.length}: ${stages[stageIndex].label}.`
      : playback === 'paused' ? `Paused at decision stage ${stageIndex + 1} of ${stages.length}.`
        : playback === 'complete' ? `Proof ${proofRuns} complete. All ${stages.length} decision stages are available.`
          : 'Ready to run the proof.'

  return <main className="judge-demo">
    <header className="judge-header">
      <a href="/" className="judge-brand" aria-label="CORA home"><span><GitBranch size={19} /></span><div><strong>CORA</strong><small>Judge Mode</small></div></a>
      <div className="judge-header-meta"><span><Sparkles size={13} /> Simulated demo data</span><span>{superset ? `${superset.dataset.id} v${superset.dataset.version}` : 'Loading artifact'}</span></div>
    </header>
    <nav className="judge-act-nav" aria-label="Five-act presentation">
      <div role="tablist" aria-label="Judge story acts" onKeyDown={onTabsKeyDown}>
        {ACTS.map((act, index) => <button key={act} ref={element => { tabRefs.current[index] = element }} id={`judge-act-tab-${index + 1}`} role="tab" aria-selected={activeAct === index} aria-controls={`judge-act-panel-${index + 1}`} tabIndex={activeAct === index ? 0 : -1} onClick={() => selectAct(index)}><b>{index + 1}</b><span>{act}</span></button>)}
      </div>
      <div className="judge-act-count">Act {activeAct + 1} / 5</div>
    </nav>
    <div className="judge-stage">
      <section className="judge-act" id={`judge-act-panel-${activeAct + 1}`} role="tabpanel" aria-labelledby={`judge-act-tab-${activeAct + 1}`} tabIndex={0}>
        {activeAct === 0 && <ActProblem benchmark={benchmark} superset={superset} />}
        {activeAct === 1 && <ActDecision trace={selectedTrace} stages={stages} stageIndex={stageIndex} selectedRoute={selectedRoute} onRouteChange={route => { setSelectedRoute(route); setStageIndex(0); if (playback === 'complete') setPlayback('paused') }} playback={playback} />}
        {activeAct === 2 && <ActEvidence benchmark={benchmark} routineTrace={routineTrace} escalationTrace={escalationTrace} superset={superset} />}
        {activeAct === 3 && <ActTrust fallbacks={guardFallbacks} superset={superset} claimEligible={claimEligible} claimValue={claimValue} />}
        {activeAct === 4 && <ActImpact benchmark={benchmark} superset={superset} routing={routingEvidence} claimEligible={claimEligible} claimValue={claimValue} />}
      </section>
      <footer className="judge-controls" aria-label="Judge proof controls">
        <div className="judge-primary-controls">
          <button className="judge-run" onClick={() => void runProof()} disabled={playback === 'loading'}>{playback === 'loading' ? <RefreshCw size={16} className="spin" /> : <Play size={16} />}{playback === 'loading' ? 'Running proof...' : proofRuns ? 'Run proof again' : 'Run proof'}</button>
          <button className="judge-secondary" onClick={reset} disabled={playback === 'idle' && !routineTrace} aria-label="Reset proof"><RotateCcw size={15} /> Reset</button>
          {(playback === 'playing' || playback === 'paused') && <button className="judge-secondary" onClick={() => setPlayback(playback === 'playing' ? 'paused' : 'playing')} aria-label={playback === 'playing' ? 'Pause trace playback' : 'Resume trace playback'}>{playback === 'playing' ? <Pause size={15} /> : <Play size={15} />}{playback === 'playing' ? 'Pause' : 'Resume'}</button>}
        </div>
        <div className="judge-progress-wrap">
          <div className="judge-progress-copy"><span aria-live="polite">{statusMessage}</span><strong>{playback === 'loading' ? 'Loading' : `${routineTrace ? stageIndex + 1 : 0}/${stages.length}`}</strong></div>
          <div className="judge-progress" role="progressbar" aria-label="Proof progress" aria-valuemin={0} aria-valuemax={stages.length} aria-valuenow={playback === 'loading' ? 0 : routineTrace ? stageIndex + 1 : 0}><span style={{ width: playback === 'loading' ? '8%' : `${routineTrace ? ((stageIndex + 1) / stages.length) * 100 : 0}%` }} /></div>
        </div>
        <div className="judge-step-controls" aria-label="Presentation navigation">
          {activeAct === 1 && routineTrace && <><button onClick={() => stepStage(-1)} disabled={stageIndex === 0} aria-label="Previous decision stage"><ArrowLeft size={15} /></button><button onClick={() => stepStage(1)} disabled={stageIndex === stages.length - 1} aria-label="Next decision stage"><ArrowRight size={15} /></button></>}
          <button onClick={() => selectAct(activeAct - 1, true)} disabled={activeAct === 0} aria-label="Previous act"><ArrowLeft size={15} /> Act</button>
          <button onClick={() => selectAct(activeAct + 1, true)} disabled={activeAct === ACTS.length - 1} aria-label="Next act">Act <ArrowRight size={15} /></button>
        </div>
      </footer>
    </div>
    {error && <div className="judge-error" role="alert"><AlertTriangle size={16} /><span>{error}</span><button onClick={() => void (superset ? runProof() : loadEvidence())}>Retry</button></div>}
  </main>
}

function ActHeader({ number, eyebrow, title, description }: { number: string; eyebrow: string; title: string; description: string }) {
  return <header className="judge-act-header"><span>{number}</span><div><p>{eyebrow}</p><h1>{title}</h1><div>{description}</div></div></header>
}

function ActProblem({ benchmark, superset }: { benchmark: Benchmark | null; superset: SupersetEvidence | null }) {
  const baseline = benchmark?.results.find(result => result.strategy === 'large_only')
  return <div className="judge-act-layout judge-problem" data-testid="act-1">
    <div className="judge-act-lead"><ActHeader number="01" eyebrow="Problem / baseline" title="One expensive model is not a quality strategy." description="Teams often send every request, every repeated token, and every risk level down the same path. The bill grows, but quality is still assumed rather than checked." /><div className="judge-thesis"><ShieldCheck size={21} /><span><strong>CORA changes the unit of optimization.</strong> It rejects known quality misses before execution, then minimizes cost per verified result.</span></div></div>
    <div className="judge-baseline-card"><span className="judge-card-label">Frozen baseline</span><strong>{baseline ? money(baseline.total_estimated_cost_usd) : 'Loading'}</strong><p>Large-model-only estimated cost across {benchmark?.fixture_count ?? 'the'} evaluation fixtures.</p><dl><div><dt>Verified success</dt><dd>{baseline ? percent(baseline.success_rate * 100) : '—'}</dd></div><div><dt>Average quality</dt><dd>{baseline ? percent(baseline.average_quality * 100) : '—'}</dd></div><div><dt>Evidence class</dt><dd>{evidenceLabel(benchmark?.evidence_type)}</dd></div></dl><small>Frozen {superset?.dataset.frozen_at ?? benchmark?.dataset_frozen_at ?? 'artifact loading'} · all costs are simulated demo estimates.</small></div>
    <div className="judge-problem-strip" aria-label="Baseline problems"><span><b>1</b><strong>Repeated context</strong><small>Paying again for information already present.</small></span><span><b>2</b><strong>Fixed routing</strong><small>Using the same capacity for routine and difficult work.</small></span><span><b>3</b><strong>Unchecked output</strong><small>Returning an answer before testing required quality.</small></span></div>
  </div>
}

function ActDecision({ trace, stages, stageIndex, selectedRoute, onRouteChange, playback }: { trace: RunResult | null; stages: DecisionStage[]; stageIndex: number; selectedRoute: RouteKey; onRouteChange: (route: RouteKey) => void; playback: PlaybackState }) {
  const current = stages[stageIndex]
  return <div className="judge-act-layout judge-decision" data-testid="act-2">
    <ActHeader number="02" eyebrow="Actual decision trace" title="Watch the route earn its answer." description="Eligibility runs before generation, so known policy misses spend no tokens. Remaining stages come from trace events, plan fields, attempts, and recovery evidence." />
    <div className="judge-route-switch" role="group" aria-label="Trace route"><button aria-pressed={selectedRoute === 'routine'} onClick={() => onRouteChange('routine')}>Routine route</button><button aria-pressed={selectedRoute === 'escalation'} onClick={() => onRouteChange('escalation')}>Escalation route</button></div>
    <div className="judge-trace" aria-label="Trace-driven decision stages">{stages.map((stage, index) => { const reached = Boolean(trace) && (playback === 'complete' || index <= stageIndex); return <div key={stage.key} className={`${index === stageIndex ? 'active' : ''} ${reached ? 'reached' : ''} ${stage.caution ? 'caution' : ''}`} aria-current={index === stageIndex ? 'step' : undefined} aria-label={`${stage.label}: ${reached ? stage.detail : 'not reached'}`}><span>{index + 1}</span><strong>{stage.label}</strong><small>{stage.observed ? 'Trace' : 'Derived'}</small></div> })}</div>
    <article className={`judge-stage-detail ${current.caution ? 'caution' : ''}`} aria-live="polite"><div><span>{current.observed ? <CheckCircle2 size={18} /> : <AlertTriangle size={18} />}</span><p>Stage {stageIndex + 1} · {current.observed ? 'reported by execution' : 'derived from returned evidence'}</p></div><h2>{current.label}</h2><strong>{current.plain}</strong><p>{trace ? current.detail : 'Run the proof to replace this explanation with returned execution evidence.'}</p></article>
    <aside className="judge-trace-summary"><span><small>Run state</small><strong>{trace ? words(trace.status) : 'waiting'}</strong></span><span><small>Selected model</small><strong>{trace?.execution_plan?.model_id ?? 'not reported'}</strong></span><span><small>Attempts</small><strong>{trace?.attempts.length ?? 0}</strong></span><span><small>Run ID</small><strong>{trace?.run_id ?? 'created after proof'}</strong></span></aside>
  </div>
}

function ActEvidence({ benchmark, routineTrace, escalationTrace, superset }: { benchmark: Benchmark | null; routineTrace: RunResult | null; escalationTrace: RunResult | null; superset: SupersetEvidence | null }) {
  const activeTrace = escalationTrace ?? routineTrace
  const baseline = activeTrace?.baseline_comparison
  const rejected = activeTrace?.attempts.filter(attempt => !attempt.passed) ?? []
  const selected = activeTrace?.attempts.find(attempt => attempt.passed)
  const checks = activeTrace?.attempts.flatMap(attempt => attempt.verification) ?? []
  const costRows = activeTrace ? Object.entries(activeTrace.cost_breakdown) : []
  return <div className="judge-act-layout judge-evidence-act" data-testid="act-3">
    <ActHeader number="03" eyebrow="Measured evidence" title="The receipt includes every attempt." description="Baseline and CORA are shown together. Failed candidates, verification, escalation, tokens, and evidence classification stay in view." />
    <div className="judge-comparison" aria-label="Baseline versus CORA evidence"><article><span>Baseline</span><strong>{baseline ? money(baseline.estimated_cost_usd) : 'Run proof'}</strong><small>{baseline?.baseline_tokens ?? '—'} tokens · {baseline?.model_id ?? 'frontier model'}</small></article><ArrowRight size={20} /><article className="cora"><span>CORA total</span><strong>{activeTrace ? money(activeTrace.estimated_cost_usd) : 'Run proof'}</strong><small>{activeTrace ? activeTrace.total_input_tokens + activeTrace.total_output_tokens : '—'} tokens · all attempts</small></article><article className="delta"><span>Estimated difference</span><strong>{baseline ? money(baseline.estimated_savings_usd) : '—'}</strong><small>{baseline ? percent(baseline.estimated_savings_percent) : 'Awaiting proof'}</small></article></div>
    <div className="judge-evidence-columns">
      <section aria-label="Selected and rejected alternatives"><h2>Route alternatives</h2><div className="judge-choice selected"><Check size={15} /><span><strong>Selected</strong><small>{selected ? `${selected.model_id} · passed ${selected.verification.length} checks` : 'No verified selection yet'}</small></span></div>{rejected.length ? rejected.map(attempt => <div className="judge-choice rejected" key={attempt.attempt}><XCircle size={15} /><span><strong>Rejected attempt {attempt.attempt}</strong><small>{attempt.model_id} · {attempt.verification.filter(check => !check.passed).map(check => check.reason).join(' ') || 'did not pass'}</small></span></div>) : <div className="judge-choice muted"><CheckCircle2 size={15} /><span><strong>No rejected attempt reported</strong><small>The selected route may have passed first time.</small></span></div>}<div className="judge-choice"><RefreshCw size={15} /><span><strong>Escalation / recovery</strong><small>{activeTrace?.recovery_actions.map(action => action.reason).join(' ') || 'No recovery action reported.'}</small></span></div></section>
      <section aria-label="Verification evidence"><h2>Verification</h2><div className="judge-mini-metrics"><span><strong>{checks.filter(check => check.passed).length}/{checks.length || '—'}</strong><small>checks passed</small></span><span><strong>{activeTrace ? percent(activeTrace.quality_score * 100) : '—'}</strong><small>evaluated quality</small></span><span><strong>{activeTrace?.latency_ms ?? '—'} ms</strong><small>total latency</small></span></div><ul>{checks.slice(0, 4).map((check, index) => <li key={`${check.evaluator}-${index}`}><b>{check.passed ? 'Pass' : 'Fail'}</b><span>{words(check.evaluator)} · {check.deterministic ? 'rule-based check' : 'evaluated check'}</span></li>)}</ul></section>
      <section aria-label="All cost evidence and classification"><h2>Cost & classification</h2><dl className="judge-cost-list">{costRows.length ? costRows.map(([name, value]) => <div key={name}><dt>{words(name)}</dt><dd>{money(value)}</dd></div>) : <div><dt>All-attempt total</dt><dd>Run proof</dd></div>}</dl><p><b>Run evidence:</b> {evidenceLabel(activeTrace?.metric_sources?.cost ?? activeTrace?.metric_sources?.estimated_cost_usd)}</p><p><b>Artifact evidence:</b> {evidenceLabel(superset?.metric_provenance ?? benchmark?.evidence_type)}</p></section>
    </div>
  </div>
}

function ActTrust({ fallbacks, superset, claimEligible, claimValue }: { fallbacks: SupersetItem[]; superset: SupersetEvidence | null; claimEligible: boolean; claimValue: number | null | undefined }) {
  const guard = superset?.metrics.quality_guard
  const gate = superset?.metrics.quality_regression_gate
  return <div className="judge-act-layout judge-trust" data-testid="act-4" aria-label="Quality claim status">
    <ActHeader number="04" eyebrow="Trust / quality guard" title="Optimizes aggressively. Stops when quality is at risk." description="A cheaper candidate can pass task checks and still miss the preregistered quality floor. CORA rejects that candidate, pays for the safer fallback, and counts both." />
    <div className="judge-trust-banner"><ShieldCheck size={25} /><div><strong>{guard ? `${guard.fallback_count} quality-guard fallbacks` : 'Loading guard evidence'}</strong><span>{guard ? `${money(guard.candidate_cost_usd)} candidate cost + ${money(guard.fallback_cost_usd)} fallback cost, both included.` : 'Waiting for the artifact.'}</span></div><div className={claimEligible ? 'eligible' : 'suppressed'}><small>Full-system claim</small><strong>{!superset ? 'Loading' : claimEligible ? 'Eligible' : 'Suppressed'}</strong><span>{claimEligible && claimValue != null ? `${percent(claimValue * 100)} estimated savings` : gate ? `${words(gate.status)} · artifact gate` : 'Not reported'}</span></div></div>
    <div className="judge-fallbacks" aria-label="Five quality guard fallbacks">{fallbacks.slice(0, 5).map((item, index) => <article key={item.fixture_id}><span>{index + 1}</span><div><strong>{words(item.fixture_id.replace('sup-eval-', ''))}</strong><small>{words(item.task_type)}</small></div><div className="judge-quality-line"><b>{percent((item.quality_guard?.candidate_quality ?? 0) * 100)}</b><i /><b>{percent((item.quality_guard?.required_floor ?? 0) * 100)} floor</b></div><div><small>Rejected</small><strong>{item.quality_guard?.candidate_model_path.join(' → ') || 'candidate'}</strong></div><ArrowRight size={15} /><div><small>Safe fallback</small><strong>{item.quality_guard?.fallback_model_path.join(' → ') || 'fallback'}</strong></div><b className="judge-fallback-cost">{money((item.quality_guard?.candidate_cost_usd ?? 0) + (item.quality_guard?.fallback_cost_usd ?? 0))}</b></article>)}{!fallbacks.length && <div className="judge-empty">No fallback rows were returned. Judge Mode will not invent them.</div>}</div>
    <p className="judge-trust-note"><AlertTriangle size={14} /> Eligibility is read from <b>claimable savings</b> plus the artifact's suppression flag. It is never assumed from a successful-looking route.</p>
  </div>
}

function ActImpact({ benchmark, superset, routing, claimEligible, claimValue }: { benchmark: Benchmark | null; superset: SupersetEvidence | null; routing: RoutingEvidence | null; claimEligible: boolean; claimValue: number | null | undefined }) {
  const primary = superset?.metrics.primary_cost_per_verified_success
  const tokenChanges = superset?.metrics.token_changes
  const limitations = [...(superset?.limitations ?? []), ...(routing?.limitations ?? [])]
  return <div className="judge-act-layout judge-impact" data-testid="act-5">
    <ActHeader number="05" eyebrow="Impact / integrations / limits" title="A measurable policy between applications and models." description="CORA gives teams one provider-neutral decision layer: optimize context, compare routes, verify outputs, recover safely, and account for the full path." />
    <div className="judge-impact-metrics"><article><CircleDollarSign size={19} /><span>Full-system savings claim</span><strong>{claimEligible && claimValue != null ? percent(claimValue * 100) : 'Suppressed'}</strong><small>{evidenceLabel(superset?.metric_provenance)}</small></article><article><ShieldCheck size={19} /><span>Cost / verified result</span><strong>{primary ? money(primary.full_cora_usd) : '—'}</strong><small>Baseline {primary ? money(primary.large_original_usd) : '—'}</small></article><article><Zap size={19} /><span>Context tokens removed</span><strong>{tokenChanges?.optimized_context_tokens_saved ?? '—'}</strong><small>Total route tokens can rise when safe fallback is needed.</small></article><article><Timer size={19} /><span>Routing overhead</span><strong>{benchmark ? `${benchmark.metrics.added_routing_latency_ms.toFixed(0)} ms` : '—'}</strong><small>Simulated demo estimate</small></article></div>
    <div className="judge-impact-columns"><section><h2>Integration surfaces</h2><div className="judge-integrations"><span><b>REST API</b><small>HTTP endpoints for application services.</small></span><span><b>MCP</b><small>Tool protocol for AI assistants and agents.</small></span><span><b>Python SDK</b><small>Typed client for Python systems.</small></span><span><b>TypeScript SDK</b><small>Typed client for web and Node.js systems.</small></span></div></section><section><h2>Boundaries judges should know</h2><ul>{limitations.slice(0, 4).map(limit => <li key={limit}>{limit}</li>)}{!limitations.length && <li>Loading artifact limitations.</li>}</ul></section><section><h2>Evidence identity</h2><dl><div><dt>Artifact</dt><dd>{superset?.artifact_id ?? 'Loading'}</dd></div><div><dt>Dataset</dt><dd>{superset ? `${superset.dataset.id} v${superset.dataset.version}` : 'Loading'}</dd></div><div><dt>Router</dt><dd>{routing ? `${routing.model_version} · ${routing.production_router || routing.deployment?.experimental === false ? 'production' : 'experimental'}` : 'Loading'}</dd></div><div><dt>Fixture count</dt><dd>{superset?.dataset.fixture_count ?? benchmark?.fixture_count ?? '—'}</dd></div></dl></section></div>
    <blockquote><GitBranch size={20} /> Model choice becomes a measurable governance policy, not a guess hidden inside application code.</blockquote>
  </div>
}

/* Legacy implementation retained by the workspace edit layer; intentionally excluded.
import { useEffect, useState } from 'react'
import { ArrowRight, Check, CircleDollarSign, GitBranch, Play, ShieldCheck, Sparkles, Timer, Zap } from 'lucide-react'
import type { RunResult } from './api/types'
import './JudgeDemo.css'
import './JudgeDemo.polish.css'

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api/v1'
const JUDGE_BENCHMARK_REQUEST = {
  dataset_id: 'cora-v1',
  split: 'evaluation',
  strategies: ['large_only', 'small_only', 'static', 'cora'],
}

type BenchmarkItem = {
  strategy: string
  fixture_id: string
  passed: boolean
  quality_score: number
  attempts: string[]
  total_estimated_cost_usd: number
  tokens: number
  token_source: string
  price_source: string
  latency_ms: number
}

type PanelStudy = {
  annotator_count: number
  human_annotators: number
  live_provider_calls: number
  agreement: { fleiss_kappa_binary_pass: number; pairwise_binary_agreement: number }
  panel_quality_adjusted_savings: { value: number }
  strategy_summary: { strategy: string; strict_majority_passes: number; mean_proxy_quality: number }[]
}

type Benchmark = {
  benchmark_id: string
  dataset_id: string
  demo_data: boolean
  evidence_type: string
  dataset_split: string
  dataset_version: string
  dataset_frozen_at: string
  fixture_count: number
  methodology: string
  metrics: {
    primary_metric: { value: number; quality_retention: number }
    cost_per_verified_success_usd: number
    added_routing_latency_ms: number
    loss_cases: { fixture_id: string; cost_delta_usd: number; attempts: string[] }[]
    direct_large_cases: string[]
  }
  results: { strategy: string; label: string; success_rate: number; average_quality: number; total_estimated_cost_usd: number }[]
  items: BenchmarkItem[]
  optimization_metrics: {
    information_loss_failures: number
    metric_source: string
  }
}

type CuratedCompressionScenario = {
  scenario_id: string
  fixture_id: string
  large_original_cost_usd: number
  full_cora_cost_usd: number
  full_cora_cost_delta_usd: number
  original_context_tokens: number
  optimized_context_tokens: number
  optimization_method: string
  optimizer_id: string
  optimizer_version: string
  metric_provenance: string
}

type SupersetItem = {
  strategy: string
  fixture_id: string
  task_type: string
  passed: boolean
  estimated_cost_usd: number
  attempts: string[]
  recovery_actions: { action: string; reason: string }[]
  cost_breakdown: Record<string, number>
  metric_source: string
}

type SupersetEvidence = {
  artifact_id: string
  artifact_version: string
  evidence_type: string
  configuration_sha256: Record<string, string>
  dataset: {
    id: string
    version: string
    frozen_at: string
    evaluation_fixture_ids_sha256: string
  }
  curated_scenario_evidence: CuratedCompressionScenario[]
  items: SupersetItem[]
  limitations: string[]
  metrics: {
    claimable_full_cora_vs_large_original_savings: number | null
    full_cora_vs_large_original_savings: number
    primary_cost_per_verified_success: {
      full_cora_usd: number
      large_original_usd: number
      metric_provenance: string
    }
    quality_guard: {
      status: string
      fallback_count: number
      fallback_cost_usd: number
      candidate_cost_usd: number
      refused_optimization_count: number
      metric_provenance: string
    }
    quality_regression_gate: {
      claim_suppressed: boolean
      status: string
      observed_maximum_fixture_quality_regression: number
      maximum_fixture_quality_regression: number
      metric_provenance: string
    }
  }
}

type RoutingEvidence = {
  artifact_sha256: string
  model_version: string
  generated_at: string
  evidence_type: string
  production_router: boolean
  status: string
  limitations: string[]
}

async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { headers: { 'Content-Type': 'application/json' }, ...options })
  if (!response.ok) throw new Error(`Request failed (${response.status})`)
  return response.json() as Promise<T>
}

function money(value = 0) { return value >= 0.01 ? `$${value.toFixed(3)}` : `$${value.toFixed(6)}` }
function percent(value = 0) { return `${value.toFixed(1)}%` }

export default function JudgeDemo() {
  const [benchmark, setBenchmark] = useState<Benchmark | null>(null)
  const [panel, setPanel] = useState<PanelStudy | null>(null)
  const [easy, setEasy] = useState<BenchmarkItem | null>(null)
  const [hard, setHard] = useState<BenchmarkItem | null>(null)
  const [smallTrace, setSmallTrace] = useState<RunResult | null>(null)
  const [escalationTrace, setEscalationTrace] = useState<RunResult | null>(null)
  const [superset, setSuperset] = useState<SupersetEvidence | null>(null)
  const [routingEvidence, setRoutingEvidence] = useState<RoutingEvidence | null>(null)
  const [proofRuns, setProofRuns] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    void Promise.all([
      api<Benchmark>('/benchmark/run', { method: 'POST', body: JSON.stringify(JUDGE_BENCHMARK_REQUEST) }),
      api<PanelStudy>('/benchmark/simulated-panel'),
      api<SupersetEvidence>('/evidence/superset'),
      api<RoutingEvidence>('/evidence/routing'),
    ])
      .then(([nextBenchmark, nextPanel, nextSuperset, nextRoutingEvidence]) => {
        setBenchmark(nextBenchmark)
        setPanel(nextPanel)
        setSuperset(nextSuperset)
        setRoutingEvidence(nextRoutingEvidence)
      })
      .catch(() => setError('Judge evidence is unavailable. Confirm the CORA API configuration and retry.'))
  }, [])

  const runProof = async () => {
    setBusy(true)
    setError(null)
    try {
      const executionId = crypto.randomUUID()
      const [nextBenchmark, nextSmallTrace, nextEscalationTrace] = await Promise.all([
        api<Benchmark>('/benchmark/run', {
          method: 'POST',
          body: JSON.stringify(JUDGE_BENCHMARK_REQUEST),
        }),
        api<RunResult>('/agent/run', {
          method: 'POST',
          body: JSON.stringify({
            fixture_id: 'cls-eval-1',
            prompt: `Classify this support ticket: My invoice contains a duplicate charge. Judge execution ${executionId}.`,
            task_type: 'classification',
            expected_answer: { label: 'billing', confidence: 0.96 },
            retention_mode: 'metadata_only',
            compare_baseline: true,
            constraints: { quality_threshold: 1 },
          }),
        }),
        api<RunResult>('/agent/run', {
          method: 'POST',
          body: JSON.stringify({
            fixture_id: 'rsn-eval-1',
            prompt: `Calculate: a budget of 1200 is reduced by 15 percent. What remains? Judge execution ${executionId}.`,
            task_type: 'complex_reasoning',
            expected_answer: 1020,
            retention_mode: 'metadata_only',
            compare_baseline: true,
            constraints: { quality_threshold: 1 },
          }),
        }),
      ])
      const coraItems = nextBenchmark.items.filter(item => item.strategy === 'cora')
      const easyRun = coraItems.find(item => item.fixture_id === 'cls-eval-1')
      const hardRun = coraItems.find(item => item.fixture_id === 'rsn-eval-1')
      if (!easyRun || !hardRun) throw new Error('Required deterministic fixtures are absent.')
      if (nextSmallTrace.status !== 'COMPLETED' || nextEscalationTrace.status !== 'COMPLETED') {
        throw new Error('Required execution traces did not verify.')
      }
      setBenchmark(nextBenchmark)
      setEasy(easyRun)
      setHard(hardRun)
      setSmallTrace(nextSmallTrace)
      setEscalationTrace(nextEscalationTrace)
      setProofRuns(count => count + 1)
    } catch {
      setError('The proof could not complete. Confirm the backend is healthy and retry.')
    } finally {
      setBusy(false)
    }
  }

  const compression = superset
    ? [...superset.curated_scenario_evidence].sort((left, right) => left.full_cora_cost_delta_usd - right.full_cora_cost_delta_usd)[0]
    : null
  const refusal = superset?.items.find(item => item.strategy === 'full_cora' && item.task_type === 'policy_ad_review' && !item.passed) ?? null
  const qualityGate = superset?.metrics.quality_regression_gate ?? null

  return <main className="judge-demo">
    <header className="judge-header">
      <a href="/" className="judge-brand"><span><GitBranch size={21} /></span><div><strong>CORA</strong><small>Cost-Optimized Response Agent</small></div></a>
      <div className="judge-evidence"><Sparkles size={14} /> Simulated demo data</div>
    </header>

    <section className="judge-opening">
      <p>Judge Mode · Evidence-backed review</p>
      <h1>Reduce AI cost without sacrificing verified quality</h1>
      <div><strong>CORA changes the decision.</strong><span>Optimize the context. Route to the smallest sufficient model. Verify before returning.</span></div>
      <button onClick={() => void runProof()} disabled={busy}><Play size={18} /> {busy ? 'Running the proof...' : 'Run the 3-minute proof'}</button>
      <small className="judge-proof-scope">Frozen {benchmark?.dataset_id ?? 'cora-v1'} evaluation fixtures · actual CORA execution plus artifact evidence · all attempts included</small>
      <div className="judge-live-status" aria-live="polite">{busy ? 'Executing two curated routes and collecting verification evidence.' : proofRuns ? `Execution ${proofRuns} complete.` : 'Ready. Expected completion is under three minutes.'}</div>
      {error && <aside role="alert">{error} <button className="judge-retry" onClick={() => void runProof()}>Retry</button></aside>}
    </section>

    <section className="judge-requests">
      <DemoRequest number="01" title="Routine work stays economical" description="Actual cora-v1 execution" run={easy} trace={smallTrace} expected="Small model → deterministic verification → pass" />
      <ArrowRight className="judge-arrow" size={28} />
      <DemoRequest number="02" title="Difficult work earns escalation" description="Actual cora-v1 execution" run={hard} trace={escalationTrace} expected="Small fails → next capable tier passes → answer returned" />
    </section>

    <section className="judge-control-evidence" aria-label="Four curated judge scenarios">
      <div className="judge-section-heading"><div><p>Four curated scenarios</p><h2>Execution where possible. Artifacts where required.</h2></div><span>{superset?.evidence_type.replaceAll('_', ' ') ?? 'Loading evidence'}</span></div>
      <div className="judge-evidence-grid">
        <article aria-label="Compression win evidence">
          <strong>03 · Compression win</strong>
          {compression ? <><b>Artifact observed</b><span>{compression.fixture_id}: {compression.original_context_tokens} → {compression.optimized_context_tokens} context tokens via {compression.optimization_method.replaceAll('_', ' ')}.</span><span>Baseline {money(compression.large_original_cost_usd)} · CORA {money(compression.full_cora_cost_usd)} · delta {money(compression.full_cora_cost_delta_usd)}.</span></> : <><b>Loading</b><span>Waiting for curated superset evidence.</span></>}
        </article>
        <article aria-label="Unsafe refusal evidence">
          <strong>04 · Unsafe claim refusal</strong>
          {refusal ? <><b>Verified refusal</b><span>{refusal.fixture_id} returned no verified answer. Route: {refusal.attempts.join(' → ')}.</span><span>{refusal.recovery_actions.map(action => action.action.replaceAll('_', ' ')).join(' → ') || 'No recovery action'} · all-attempt cost {money(refusal.estimated_cost_usd)}.</span></> : <><b>Unavailable</b><span>No failed policy-review fixture was returned; no refusal is fabricated.</span></>}
        </article>
        <article aria-label="Quality claim status">
          <strong>Quality claim gate</strong>
          {qualityGate ? <><b>{qualityGate.claim_suppressed ? 'Claim suppressed' : 'Claim eligible'}</b><span>Observed maximum regression {percent(qualityGate.observed_maximum_fixture_quality_regression * 100)} vs {percent(qualityGate.maximum_fixture_quality_regression * 100)} gate.</span><span>{qualityGate.claim_suppressed ? 'Raw simulated economics remain visible, but the quality-preserving savings claim is withheld.' : `${percent((superset?.metrics.claimable_full_cora_vs_large_original_savings ?? 0) * 100)} full-system estimated savings is eligible under the artifact gate.`}</span></> : <><b>Loading</b><span>Waiting for the artifact quality gate.</span></>}
        </article>
        <article aria-label="Judge proof provenance">
          <strong>Evidence identity</strong>
          <b>{superset?.artifact_id ?? 'Loading artifact'}</b>
          <span>Artifact v{superset?.artifact_version ?? '—'} · dataset {superset?.dataset.id ?? '—'} v{superset?.dataset.version ?? '—'} · frozen {superset?.dataset.frozen_at ?? '—'}.</span>
          <span>Routing {routingEvidence?.model_version ?? '—'} · {routingEvidence?.production_router ? 'production' : 'experimental, not production'} · generated {routingEvidence?.generated_at ?? '—'}.</span>
        </article>
      </div>
      {superset && <details className="judge-metadata"><summary>Evidence hashes and limitations</summary><dl><div><dt>Fixture IDs SHA-256</dt><dd>{superset.dataset.evaluation_fixture_ids_sha256}</dd></div>{Object.entries(superset.configuration_sha256).map(([name, hash]) => <div key={name}><dt>{name} SHA-256</dt><dd>{hash}</dd></div>)}<div><dt>Routing artifact SHA-256</dt><dd>{routingEvidence?.artifact_sha256 ?? 'Unavailable'}</dd></div></dl><ul>{[...superset.limitations, ...(routingEvidence?.limitations ?? [])].map(item => <li key={item}>{item}</li>)}</ul></details>}
    </section>

    <section className="judge-benchmark">
      <div className="judge-section-heading"><div><p>Locked scenario evaluation</p><h2>One contract. Four routing strategies.</h2></div><span>{benchmark?.fixture_count ?? 16} {benchmark?.dataset_split ?? 'evaluation'} fixtures · v{benchmark?.dataset_version ?? '1.0.0'}</span></div>
      <div className="judge-methodology"><ShieldCheck size={18} /><div><strong>Methodology before headline</strong><p>{benchmark?.methodology ?? 'Identical prompts, output limits, and verifiers. All failed attempts and verification calls are included.'}</p><small>Frozen {benchmark?.dataset_frozen_at ?? 'before reporting'} · Simulated values are not presented as live-model evidence.</small></div></div>
        {panel && <div className="judge-panel"><strong>{panel.annotator_count} blinded LLM proxies · {panel.human_annotators} humans · {panel.live_provider_calls} live calls</strong><span>κ {panel.agreement.fleiss_kappa_binary_pass.toFixed(3)} · {percent(panel.agreement.pairwise_binary_agreement * 100)} agreement · {percent(panel.panel_quality_adjusted_savings.value * 100)} panel-adjusted savings</span><small>Proxy simulation only. Generated invoice reconciliation is not independent billing evidence.</small></div>}
      <div className="judge-kpis">
        <JudgeMetric icon={CircleDollarSign} label="Simulated quality-adjusted savings" value={percent((benchmark?.metrics.primary_metric.value ?? 0) * 100)} />
        <JudgeMetric icon={ShieldCheck} label="Simulated quality retention" value={percent((benchmark?.metrics.primary_metric.quality_retention ?? 0) * 100)} />
        <JudgeMetric icon={Timer} label="Added routing latency" value={`${benchmark?.metrics.added_routing_latency_ms.toFixed(0) ?? 0} ms`} />
        <JudgeMetric icon={CircleDollarSign} label="Cost / verified task" value={money(benchmark?.metrics.cost_per_verified_success_usd)} />
      </div>
      <div className="judge-strategies">
        {(benchmark?.results ?? []).map(row => <article className={row.strategy === 'cora' ? 'winner' : ''} key={row.strategy}><strong>{row.label}</strong><span>{percent(row.success_rate * 100)} success</span><span>{percent(row.average_quality * 100)} quality</span><span>{money(row.total_estimated_cost_usd)}</span>{row.strategy === 'cora' && <b><Check size={13} /> Verified routing</b>}</article>)}
      </div>
      <div className="judge-honesty"><strong>{benchmark?.metrics.loss_cases.length ?? 0} disclosed loss cases</strong><span>CORA reports when escalation costs more than direct frontier use.</span><strong>{benchmark?.metrics.direct_large_cases.length ?? 0} direct-frontier cases</strong><span>High-risk work does not always start small.</span></div>
    </section>

    <section className="judge-competition">
      <div><p>Why CORA</p><h2>Routing is not enough. The result must be proven.</h2></div>
      <div className="judge-competition-grid">
        <article><strong>Static gateways</strong><span>Provider abstraction and fixed fallback</span><b>No task-level verification loop</b></article>
        <article><strong>Native routing</strong><span>Provider-local optimization</span><b>Limited cross-provider governance</b></article>
        <article><strong>Manual assignment</strong><span>Task-to-model rules</span><b>No measured adaptation</b></article>
        <article className="cora"><strong>CORA</strong><span>Provider-neutral, quality-aware routing</span><b>Verify → escalate → account</b></article>
      </div>
    </section>

    <footer className="judge-closing">
      <Zap size={26} />
      <blockquote>“CORA turns model choice from an application decision into a measurable governance policy.”</blockquote>
      <p>Next commercial proof: one design partner, real traffic, two Azure deployments, and independently defensible savings without meaningful quality loss.</p>
      <a href="/app">Open the full control plane <ArrowRight size={16} /></a>
    </footer>
  </main>
}

function DemoRequest({ number, title, description, run, trace, expected }: { number: string; title: string; description: string; run: BenchmarkItem | null; trace: RunResult | null; expected: string }) {
  return <article className="judge-request" aria-label={`${title} scenario`}>
    <span>{number}</span><h2>{title}</h2><p>{description}</p>
    {!run || !trace ? <div className="judge-pending">{expected}</div> : <>
      <div className="judge-route" aria-label={`${title} route`}>{trace.attempts.map((attempt, index) => {
        const repeatedAttempt = index > 0 && trace.attempts[index - 1].model_id === attempt.model_id
        const status = attempt.passed ? 'passed' : repeatedAttempt ? 'retry unsuccessful' : 'failed'
        return <span key={`${attempt.model_id}-${index}`} className={attempt.passed ? 'pass' : 'fail'}>{attempt.model_id}<small>{status}</small></span>
      })}</div>
      <pre aria-label={`${title} fixture`}>fixture: {run.fixture_id}{'\n'}run: {trace.run_id}{'\n'}result: {trace.status === 'COMPLETED' ? 'verified success' : 'not verified'}{'\n'}provider: {trace.execution_plan?.provider ?? 'not reported'} · model: {trace.execution_plan?.model_id ?? 'not reported'}</pre>
      <div className="judge-run-metrics" aria-label={`${title} displayed metrics`}><span><ShieldCheck size={14} /> {percent(trace.quality_score * 100)} evaluated quality</span><span><CircleDollarSign size={14} /> CORA {money(trace.estimated_cost_usd)}</span><span><CircleDollarSign size={14} /> Baseline {trace.baseline_comparison ? money(trace.baseline_comparison.estimated_cost_usd) : 'not available'}</span><span><Zap size={14} /> {trace.total_input_tokens + trace.total_output_tokens} tokens</span><span><Timer size={14} /> {trace.latency_ms} ms</span></div>
      <div className="judge-attempt-evidence" aria-label={`${title} verification and all-attempt costs`}>
        {trace.attempts.map(attempt => <div key={attempt.attempt}><strong>Attempt {attempt.attempt} · {attempt.model_id}</strong><span>{money(attempt.estimated_cost_usd)} · {attempt.input_tokens + attempt.output_tokens} tokens · {attempt.latency_ms} ms</span><small>{attempt.verification.map(check => `${check.evaluator}: ${check.passed ? 'pass' : 'fail'} (${check.deterministic ? 'deterministic' : 'evaluated'})`).join(' · ')}</small></div>)}
        <dl>{Object.entries(trace.cost_breakdown).map(([component, value]) => <div key={component}><dt>{component.replaceAll('_', ' ')}</dt><dd>{money(value)}</dd></div>)}</dl>
      </div>
      <small className="judge-run-source">Tokens: {run.token_source} · prices: {run.price_source} · benchmark {run.fixture_id}</small>
      <strong className="judge-saving">All unsuccessful and escalated attempts are included.</strong>
    </>}
  </article>
}

function JudgeMetric({ icon: Icon, label, value }: { icon: typeof ShieldCheck; label: string; value: string }) {
  const isLoss = label.toLowerCase().includes('savings') && value.startsWith('-')
  return <article className={isLoss ? 'negative' : ''}><Icon size={18} /><span>{label}</span><strong>{value}</strong></article>
}
*/
