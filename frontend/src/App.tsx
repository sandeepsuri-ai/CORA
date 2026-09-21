import { lazy, type FormEvent, type KeyboardEvent, Suspense, useEffect, useRef, useState } from 'react'
import {
  Activity,
  ArrowRight,
  BarChart3,
  Bot,
  Calculator,
  Check,
  ChevronRight,
  CircleDollarSign,
  Copy,
  Cpu,
  Database,
  FlaskConical,
  Gauge,
  GitBranch,
  Globe2,
  Info,
  Layers3,
  Mail,
  Menu,
  Minimize2,
  Play,
  RefreshCw,
  RotateCcw,
  Server,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Timer,
  X,
  Zap,
} from 'lucide-react'
import './App.css'

const StrategyComparisonChart = lazy(() => import('./BenchmarkCharts.tsx').then((module) => ({ default: module.StrategyComparisonChart })))
const CostQualityFrontier = lazy(() => import('./BenchmarkCharts.tsx').then((module) => ({ default: module.CostQualityFrontier })))

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api/v1'

type Tab = 'overview' | 'playground' | 'context' | 'benchmark' | 'models' | 'governance' | 'diagnostics' | 'about'

const dashboardTabs: Tab[] = ['overview', 'playground', 'context', 'benchmark', 'models', 'governance', 'diagnostics', 'about']

function initialDashboardTab(): Tab {
  const hash = window.location.hash.slice(1)
  return dashboardTabs.includes(hash as Tab) ? hash as Tab : 'overview'
}

type GovernanceData = {
  project: { id: string; name: string; active: boolean }
  quota: { period: string; limits: { requests: number; tokens: number; estimated_cost_usd: number }; used: { requests: number; tokens: number; estimated_cost_usd: number }; remaining: { requests: number; tokens: number; estimated_cost_usd: number }; exceeded: boolean }
  policy: { version: number; min_quality: number; max_cost_usd: number; max_latency_ms: number; allowed_tiers: string[]; allowed_providers: string[] }
  billing: { authoritative_billing: boolean; requests: number; tokens: number; estimated_cost_usd: number; baseline_estimated_cost_usd: number; estimated_savings_usd: number }
  audit: { id: string; event_type: string; status: string; actor: string; created_at: string }[]
}

type Summary = {
  total_requests: number
  completed_requests: number
  failed_requests: number
  total_estimated_cost_usd: number
  baseline_estimated_cost_usd: number
  estimated_cost_savings_percent: number
  total_tokens: number
  baseline_tokens: number
  token_savings_percent: number
  average_quality: number
  average_latency_ms: number
  cost_per_successful_task_usd: number
  escalation_rate: number
  first_attempt_success_rate: number
  cache_hit_rate: number
  model_selection_distribution: Record<string, number>
  performance_by_task_type: Record<string, { requests: number; success_rate: number; average_quality: number; estimated_cost_usd: number; average_latency_ms: number }>
  recent_runs: RecentRun[]
}

type RecentRun = {
  run_id: string
  created_at: string
  prompt_preview: string
  task_type: string
  status: string
  selected_model: string | null
  attempt_count: number
  quality_score: number
  estimated_cost_usd: number
  latency_ms: number
  cache_hit: boolean
}

type Verification = {
  evaluator: string
  evaluator_version?: string
  score: number
  passed: boolean
  deterministic: boolean
  mandatory?: boolean
  reason: string
}

type Attempt = {
  attempt: number
  model_id: string
  tier: string
  estimated_cost_usd: number
  input_tokens: number
  output_tokens: number
  latency_ms: number
  passed: boolean
  verification: Verification[]
  context_variant: string
  finish_reason: string | null
  parent_attempt: number | null
  token_source?: string
}

type ExecutionPlan = {
  plan_id: string
  context_variant: string
  compression_strategy: string
  compression_level: string
  model_id: string
  provider: string
  max_output_tokens: number
  reasoning_effort: string
  verification_strategy?: string[]
  fallback_sequence?: string[]
  expected_total_cost_usd: number
  expected_success_probability: number
  expected_cost_per_verified_success_usd: number
  estimated_information_risk: number
}

type RecoveryAction = {
  action: string
  attribution: string
  confidence: string
  reason: string
  parent_attempt: number | null
}

type RunResult = {
  run_id: string
  status: string
  answer: unknown
  quality_score: number
  estimated_cost_usd: number
  total_input_tokens: number
  total_output_tokens: number
  latency_ms: number
  routing_explanation: string
  attempts: Attempt[]
  trace: { state: string; detail: string }[]
  cache_hit: boolean
  cache_source_run_id: string | null
  baseline_comparison: {
    model_id: string
    estimated_cost_usd: number
    cora_cost_usd: number
    estimated_savings_usd: number
    estimated_savings_percent: number
    baseline_tokens: number
    cora_tokens: number
    token_savings_percent: number
    model_selection_savings_usd: number
    token_volume_savings_usd: number
  } | null
  context_optimization: ContextOptimization | null
  execution_plan: ExecutionPlan | null
  recovery_actions: RecoveryAction[]
  cost_breakdown: Record<string, number>
  metric_sources: Record<string, string>
}

type ContextOptimization = {
  compression_id: string | null
  optimized_content?: string
  content_type: string
  method: string
  original_chars?: number
  optimized_chars?: number
  original_estimated_tokens: number
  optimized_estimated_tokens: number
  estimated_tokens_saved: number
  estimated_reduction_percent: number
  changed: boolean
  reversible: boolean
  metric_source: string
  retrieval_policy: string
  optimizer_id?: string
  optimizer_version?: string
  compression_level?: string
  estimated_information_risk?: number
  skip_reason?: string | null
}

type Experiment = {
  id: string
  name: string
  status: 'DRAFT' | 'RUNNING' | 'STOPPED' | 'ROLLED_BACK'
  arms: { name: string; control: boolean }[]
  assignment_count: number
  arms_summary: Record<string, { completed: number; average_quality_score: number; average_estimated_cost_usd: number }>
  decision_reason: string | null
}

type OptimizationBenchmarkRow = {
  strategy: string
  label: string
  requests: number
  passed: number
  success_rate: number
  average_quality: number
  estimated_cost_usd: number
  total_tokens: number
  average_latency_ms: number
  first_attempt_success_rate: number
  retry_rate: number
  restoration_rate: number
  escalation_rate: number
  cost_per_verified_success_usd: number | null
  refused_optimization_count?: number
  cost_breakdown?: {
    successful_provider_attempts_usd: number
    failed_retry_escalation_usd: number
    context_optimization_usd: number
    verification_usd: number
    recovery_usd: number
    total_usd: number
  }
  quality_guard?: {
    status: string
    fallback_count: number
    candidate_cost_usd: number
    fallback_cost_usd: number
    guard_overhead_cost_usd: number
    metric_provenance: string
  }
  metric_source: string
}

type BenchmarkRow = {
  strategy: string
  label: string
  requests: number
  passed: number
  success_rate: number
  average_quality: number
  estimated_cost_usd: number
  total_tokens: number
  average_latency_ms: number
  escalation_rate: number
  inference_estimated_cost_usd: number
  verification_estimated_cost_usd: number
  total_estimated_cost_usd: number
}

type BenchmarkMetrics = {
  primary_metric: { value: number; raw_cost_savings: number; quality_retention: number; formula: string }
  cost_per_verified_success_usd: number
  added_routing_latency_ms: number
  first_attempt_success_rate: number
  success_rate_ci: { lower: number; upper: number; confidence: number }
  cost_breakdown: { inference_estimated_cost_usd: number; verification_estimated_cost_usd: number; escalation_estimated_cost_usd: number; total_estimated_cost_usd: number }
  escalation_overhead: { estimated_cost_usd: number; rate: number }
  loss_cases: { fixture_id: string; task_type: string; cost_delta_usd: number; attempts: string[] }[]
  direct_large_cases: string[]
  difficulty_distribution: Record<string, { requests: number; success_rate: number; average_quality: number; estimated_cost_usd: number }>
  performance_by_task: Record<string, { requests: number; success_rate: number; average_quality: number; estimated_cost_usd: number }>
  limitations: string[]
}

type SimulatedPanelStudy = {
  evidence_type: string
  annotator_count: number
  human_annotators: number
  live_provider_calls: number
  paid_provider_calls: number
  agreement: { fleiss_kappa_binary_pass: number; pairwise_binary_agreement: number; rating_units: number }
  strategy_summary: { strategy: string; mean_proxy_quality: number; strict_majority_passes: number; strict_majority_pass_rate: number; simulated_cost_per_majority_pass_usd: number }[]
  panel_quality_adjusted_savings: { raw_simulated_cost_savings: number; proxy_quality_retention: number; value: number }
  invoice_reconciliation: { authoritative_invoice: boolean; independent_from_telemetry: boolean; source: string; rows: { strategy: string; difference_usd: number; reconciled: boolean }[] }
  limitations: string[]
}

type BenchmarkItem = {
  strategy: string
  fixture_id: string
  split: string
  task_type: string
  risk_level: string
  passed: boolean
  quality_score: number
  attempts: string[]
  estimated_cost_usd: number
  tokens: number
  latency_ms: number
}

type Model = {
  model_id: string
  tier: string
  provider: string
  context_window: number
  structured_output: boolean
  tool_use: boolean
  input_price_per_million: number
  output_price_per_million: number
  average_latency_ms: number
  healthy: boolean
}

type PluginDiagnostic = {
  plugin_id: string
  kind: string
  implementation: 'mocked' | 'builtin' | 'adapter'
  installed: boolean
  available: boolean
  enabled: boolean
  status: 'ready' | 'disabled' | 'degraded'
  health: boolean
  version: string
  capabilities: string[]
  data_egress: boolean
  last_error: string | null
  fallback_reason: string | null
}

type AuditIntegrity = {
  valid: boolean
  scope_key: string
  verified_events: number
  legacy_unverified_events: number
  latest_sequence: number
  latest_digest: string | null
  errors: string[]
}

type SupersetOverviewEvidence = {
  artifact_id: string
  artifact_version: string
  evidence_type: string
  dataset: { id: string; version: string; frozen_at: string }
  metrics: {
    primary_cost_per_verified_success: { full_cora_usd: number; large_original_usd: number; metric_provenance: string }
    quality_guard: { fallback_count: number }
    quality_regression_gate: { claim_suppressed: boolean; status: string }
  }
  limitations: string[]
}

type HealthData = {
  mode: string
  demo_data: boolean
  provider_healthy: boolean
  routing_policy_version: string
  evaluator_version: string
  reference_store: { mode: string; encrypted_at_rest: boolean; default_ttl_seconds: number }
}

const qualityEligibilityBands = [
  { range: '0.80–0.88', route: 'Medium first', detail: 'Small is skipped when its known mock rubric cannot satisfy policy.' },
  { range: '0.89–0.96', route: 'Large direct', detail: 'Small and medium are skipped before any provider tokens are spent.' },
  { range: '> 0.96', route: 'Fail closed', detail: 'No configured tier is called when none can meet the requested floor.' },
]

const localReleaseEvidence = [
  { label: 'Deployment posture', value: 'Local gate passed', detail: 'TLS, exact migrations, auth, encrypted references' },
  { label: 'PostgreSQL smoke', value: '402.98 ms p95', detail: '50 authenticated uncached requests · 0% errors' },
  { label: 'Webhook delivery', value: 'Healthy worker', detail: 'Leased queue, retries, signatures, heartbeat' },
  { label: 'Research mode', value: 'VAEG legacy', detail: 'Active mode remains blocked by negative promotion evidence' },
]

const modelComparisons = [
  {
    family: 'OpenAI frontier',
    examples: 'GPT-5.x / GPT-6-class endpoint',
    availability: 'Catalog dependent',
    bestFit: 'General reasoning, coding, and tool workflows',
    qualityControl: 'Model output still needs application-owned verification',
    coraRole: 'Frontier candidate or escalation target',
  },
  {
    family: 'Anthropic frontier',
    examples: 'Claude Opus-class endpoint',
    availability: 'Adapter required',
    bestFit: 'Long-form synthesis and complex reasoning',
    qualityControl: 'Model output still needs task-specific evaluation',
    coraRole: 'Provider-neutral candidate after adapter registration',
  },
  {
    family: 'Google frontier',
    examples: 'Gemini Pro-class endpoint',
    availability: 'Adapter required',
    bestFit: 'Multimodal and broad-context workloads',
    qualityControl: 'Model output still needs policy and grounding checks',
    coraRole: 'Capability-filtered candidate after registration',
  },
  {
    family: 'Open and Microsoft models',
    examples: 'Phi, Llama, or Mistral deployment',
    availability: 'Endpoint dependent',
    bestFit: 'Economical, specialized, or private workloads',
    qualityControl: 'Evaluator contract stays independent of the model',
    coraRole: 'Economy or specialist candidate',
  },
  {
    family: 'CORA adaptive route',
    examples: 'Registered economy → frontier path',
    availability: 'Running locally',
    bestFit: 'Mixed workloads with quality, cost, and latency constraints',
    qualityControl: 'Profiles, verifies, escalates, and accounts for every attempt',
    coraRole: 'Decision and governance layer across models',
    featured: true,
  },
]

const headroomComparisons = [
  { capability: 'Content-aware input compression', headroom: 'JSON, code, text, images, live zones', cora: 'JSON tables, logs, prose, Python ASTs, images, and message history', status: 'Foundation' },
  { capability: 'Reversible originals', headroom: 'CCR with local retrieval and configured TTL', cora: 'Retention-governed local retrieval with TTL', status: 'Foundation' },
  { capability: 'MCP operations', headroom: 'compress, retrieve, stats', cora: 'Compression, retrieval, stats, images, memory, learning, routing', status: 'Implemented' },
  { capability: 'Transparent agent proxy and wrappers', headroom: 'Broad agent wrappers and transparent proxying', cora: 'Automatic OpenAI history optimization and generic CLI wrapper', status: 'Foundation' },
  { capability: 'AST-aware code compression', headroom: 'Multiple programming languages', cora: 'AST-equivalent Python compaction; conservative bypass otherwise', status: 'Foundation' },
  { capability: 'Cross-agent memory and failure learning', headroom: 'Shared deduplicated memory and headroom learn', cora: 'Project-scoped dedup, provenance, search, and evidence-based recommendations', status: 'Foundation' },
  { capability: 'Output shaping', headroom: 'Verbosity and reasoning-effort controls', cora: 'Verbosity steering and resume-after-tool effort routing', status: 'Foundation' },
  { capability: 'Adaptive model routing', headroom: 'Outside its compression core', cora: 'Expected-path-cost routing with verification escalation', status: 'CORA differentiator' },
  { capability: 'Governance and verification', headroom: 'Compression accuracy evaluation', cora: 'Policy, quota, deterministic verification, human-review boundary', status: 'CORA differentiator' },
]

const optimizationExample = JSON.stringify(
  Array.from({ length: 8 }, (_, index) => ({ id: index + 1, status: 'healthy', region: 'centralindia', latency_ms: 42 })),
  null,
  2,
)

const emptySummary: Summary = {
  total_requests: 0,
  completed_requests: 0,
  failed_requests: 0,
  total_estimated_cost_usd: 0,
  baseline_estimated_cost_usd: 0,
  estimated_cost_savings_percent: 0,
  total_tokens: 0,
  baseline_tokens: 0,
  token_savings_percent: 0,
  average_quality: 0,
  average_latency_ms: 0,
  cost_per_successful_task_usd: 0,
  escalation_rate: 0,
  first_attempt_success_rate: 0,
  cache_hit_rate: 0,
  model_selection_distribution: {},
  performance_by_task_type: {},
  recent_runs: [],
}

const examples = {
  easy: {
    prompt: 'Classify this support ticket: Reset password',
    task_type: 'auto',
    quality: 0.9,
    expected_answer: undefined,
  },
  hard: {
    prompt: 'Calculate the final answer for this complex reasoning problem',
    task_type: 'complex_reasoning',
    quality: 1,
    expected_answer: 42,
  },
}

const executionStages = [
  'Analyzing request',
  'Protecting critical context',
  'Evaluating optimization',
  'Comparing eligible models',
  'Executing selected plan',
  'Verifying response',
  'Escalating if required',
  'Returning verified result',
]

const integrationSnippets = {
  python: `import os
from cora_sdk import CoraClient

with CoraClient("http://localhost:8000", api_key=os.environ["CORA_API_KEY"]) as cora:
    result = cora.run({"prompt": "Classify this support ticket"})`,
  typescript: `import { CoraClient } from '@cora-ai/sdk'

const cora = new CoraClient({
  baseUrl: 'http://localhost:8000',
  apiKey: process.env.CORA_API_KEY,
})
const result = await cora.run({ prompt: 'Classify this support ticket' })`,
}

function money(value: number) {
  return value >= 0.01 ? `$${value.toFixed(3)}` : `$${value.toFixed(6)}`
}

function percent(value: number) {
  return `${value.toFixed(1)}%`
}

function metricSourceLabel(source: string) {
  const labels: Record<string, string> = {
    simulated_demo: 'Simulated demo data · simulated demo',
    simulated_estimate: 'Simulated demo data · simulated demo',
    measured_local: 'Measured locally',
    provider_reported: 'Provider reported',
    provider_reported_or_estimated: 'Provider reported or estimated',
    estimated: 'Estimated',
    character_estimate: 'Estimated character proxy',
    verification: 'Verification-derived',
  }
  return labels[source] ?? source.replaceAll('_', ' ')
}

let sessionApiKey = ''

class ApiRequestError extends Error {
  declare readonly status: number

  constructor(status: number) {
    super(`API request failed (${status})`)
    this.status = status
  }
}

async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const headers = new Headers(options?.headers)
  headers.set('Content-Type', 'application/json')
  if (sessionApiKey) headers.set('X-API-Key', sessionApiKey)
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  })
  if (!response.ok) throw new ApiRequestError(response.status)
  return response.json() as Promise<T>
}

function App() {
  const [tab, setTab] = useState<Tab>(initialDashboardTab)
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [isMobileNav, setIsMobileNav] = useState(false)
  const [copiedSnippet, setCopiedSnippet] = useState<string | null>(null)
  const mobileNavTriggerRef = useRef<HTMLButtonElement>(null)
  const [summary, setSummary] = useState<Summary>(emptySummary)
  const [benchmark, setBenchmark] = useState<BenchmarkRow[]>([])
  const [benchmarkItems, setBenchmarkItems] = useState<BenchmarkItem[]>([])
  const [benchmarkMetrics, setBenchmarkMetrics] = useState<BenchmarkMetrics | null>(null)
  const [optimizationBenchmark, setOptimizationBenchmark] = useState<OptimizationBenchmarkRow[]>([])
    const [panelStudy, setPanelStudy] = useState<SimulatedPanelStudy | null>(null)
  const [benchmarkMeta, setBenchmarkMeta] = useState<{ evidenceType: string; split: string; frozenAt: string; methodology: string; fixtureCount: number; totalFixtureCount: number }>({ evidenceType: 'simulated', split: 'evaluation', frozenAt: '', methodology: '', fixtureCount: 0, totalFixtureCount: 0 })
  const [liveReadiness, setLiveReadiness] = useState(false)
  const [models, setModels] = useState<Model[]>([])
  const [health, setHealth] = useState<HealthData | null>(null)
  const [plugins, setPlugins] = useState<PluginDiagnostic[]>([])
  const [auditIntegrity, setAuditIntegrity] = useState<AuditIntegrity | null>(null)
  const [supersetEvidence, setSupersetEvidence] = useState<SupersetOverviewEvidence | null>(null)
  const [governance, setGovernance] = useState<GovernanceData | null>(null)
  const [experiments, setExperiments] = useState<Experiment[]>([])
  const [experimentName, setExperimentName] = useState('CORA routing holdout')
  const [experimentBusy, setExperimentBusy] = useState(false)
  const [prompt, setPrompt] = useState(examples.easy.prompt)
  const [context, setContext] = useState('')
  const [optimizeContext, setOptimizeContext] = useState(false)
  const [optimizationInput, setOptimizationInput] = useState(optimizationExample)
  const [optimizationResult, setOptimizationResult] = useState<ContextOptimization | null>(null)
  const [optimizationBusy, setOptimizationBusy] = useState(false)
  const [taskType, setTaskType] = useState(examples.easy.task_type)
  const [expectedAnswer, setExpectedAnswer] = useState<number | undefined>()
  const [quality, setQuality] = useState(examples.easy.quality)
  const [maxCost, setMaxCost] = useState(0.05)
  const [maxLatency, setMaxLatency] = useState(10000)
  const [maxOutputTokens, setMaxOutputTokens] = useState(160)
  const [outputFormat, setOutputFormat] = useState('text')
  const [run, setRun] = useState<RunResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [executionStage, setExecutionStage] = useState(-1)
  const runControllerRef = useRef<AbortController | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [authRequired, setAuthRequired] = useState(false)
  const [apiKeyInput, setApiKeyInput] = useState('')
  const [authBusy, setAuthBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [monthlySpend, setMonthlySpend] = useState(10000)
  const [eligibleTraffic, setEligibleTraffic] = useState(60)
  const [compressionRate, setCompressionRate] = useState(25)
  const [verificationOverhead, setVerificationOverhead] = useState(8)
  const [benchmarkTask, setBenchmarkTask] = useState('all')
  const [benchmarkStrategy, setBenchmarkStrategy] = useState('all')
  const [benchmarkOutcome, setBenchmarkOutcome] = useState('all')
  const [benchmarkEscalation, setBenchmarkEscalation] = useState('all')

  const loadDashboard = async () => {
    try {
      const [nextHealth, nextSummary, nextBenchmark, nextModels, nextLiveReadiness, nextPanelStudy, nextPlugins, nextAuditIntegrity, nextSupersetEvidence] = await Promise.all([
        api<HealthData>('/health'),
        api<Summary>('/dashboard/summary'),
        api<{ results: BenchmarkRow[]; items: BenchmarkItem[]; metrics: BenchmarkMetrics; optimization_results?: OptimizationBenchmarkRow[]; evidence_type: string; dataset_split: string; dataset_frozen_at: string; methodology: string; fixture_count: number; total_fixture_count: number }>('/benchmark/run', {
          method: 'POST',
          body: JSON.stringify({}),
        }),
        api<Model[]>('/models'),
        api<{ configured: boolean }>('/benchmark/live/readiness'),
        api<SimulatedPanelStudy>('/benchmark/simulated-panel'),
        api<{ plugins: PluginDiagnostic[] }>('/plugins'),
        api<AuditIntegrity>('/trust/audit-integrity'),
        api<SupersetOverviewEvidence>('/evidence/superset'),
      ])
      setHealth(nextHealth)
      setSummary(nextSummary)
      setBenchmark(nextBenchmark.results)
      setBenchmarkItems(nextBenchmark.items)
      setBenchmarkMetrics(nextBenchmark.metrics)
      setOptimizationBenchmark(nextBenchmark.optimization_results ?? [])
      setBenchmarkMeta({ evidenceType: nextBenchmark.evidence_type, split: nextBenchmark.dataset_split, frozenAt: nextBenchmark.dataset_frozen_at, methodology: nextBenchmark.methodology, fixtureCount: nextBenchmark.fixture_count, totalFixtureCount: nextBenchmark.total_fixture_count })
      setLiveReadiness(nextLiveReadiness.configured)
        setPanelStudy(nextPanelStudy)
      setModels(nextModels)
      setPlugins(nextPlugins.plugins)
      setAuditIntegrity(nextAuditIntegrity)
      setSupersetEvidence(nextSupersetEvidence)
      setError(null)
      setAuthRequired(false)
    } catch (requestError) {
      if (requestError instanceof ApiRequestError && requestError.status === 401) {
        sessionApiKey = ''
        setAuthRequired(true)
        setError(null)
      } else {
        setError('CORA API data is unavailable. Check the configured service and retry.')
      }
    } finally {
      setLoading(false)
    }
  }

  const loadGovernance = async () => {
    try {
      const [project, quota, policy, billing, audit] = await Promise.all([
        api<GovernanceData['project']>('/projects/demo-project'),
        api<GovernanceData['quota']>('/projects/demo-project/quota'),
        api<GovernanceData['policy']>('/projects/demo-project/policy'),
        api<GovernanceData['billing']>('/billing/export?project_id=demo-project'),
        api<GovernanceData['audit']>('/audit-logs?project_id=demo-project&limit=8'),
      ])
      setGovernance({ project, quota, policy, billing, audit })
    } catch {
      setGovernance(null)
    }
  }

  const normalizeExperiment = (value: Partial<Experiment> & Pick<Experiment, 'id' | 'name' | 'status' | 'arms'>): Experiment => ({
    assignment_count: 0,
    arms_summary: {},
    decision_reason: null,
    ...value,
  })

  const addExperiment = async () => {
    if (!experimentName.trim()) return
    setExperimentBusy(true)
    try {
      const created = await api<Experiment>('/experiments', {
        method: 'POST',
        body: JSON.stringify({
          name: experimentName.trim(),
          arms: [
            { name: 'control', route_strategy: 'large_only', weight: 1, control: true },
            { name: 'cora', route_strategy: 'cora', weight: 1, control: false },
          ],
        }),
      })
      setExperiments((current) => [normalizeExperiment(created), ...current])
    } catch {
      setError('The experiment could not be created.')
    } finally {
      setExperimentBusy(false)
    }
  }

  const changeExperiment = async (experimentId: string, action: 'start' | 'stop' | 'rollback') => {
    setExperimentBusy(true)
    try {
      const updated = await api<Experiment>(`/experiments/${encodeURIComponent(experimentId)}/${action}`, {
        method: 'POST',
        body: JSON.stringify({ reason: `Dashboard ${action}` }),
      })
      setExperiments((current) => current.map((item) => item.id === experimentId ? normalizeExperiment({ ...item, ...updated }) : item))
    } catch {
      setError(`The experiment could not ${action}.`)
    } finally {
      setExperimentBusy(false)
    }
  }

  useEffect(() => {
    const initialization = window.setTimeout(() => {
      void loadDashboard()
      void loadGovernance()
    }, 0)
    return () => window.clearTimeout(initialization)
  }, [])

  useEffect(() => {
    const media = window.matchMedia('(max-width: 700px)')
    const syncNavigationMode = () => {
      setIsMobileNav(media.matches)
      if (!media.matches) setMobileNavOpen(false)
    }
    syncNavigationMode()
    media.addEventListener('change', syncNavigationMode)
    return () => media.removeEventListener('change', syncNavigationMode)
  }, [])

  useEffect(() => {
    if (!mobileNavOpen) return
    window.requestAnimationFrame(() => document.getElementById(`tab-${tab}`)?.focus())
  }, [mobileNavOpen, tab])

  const authenticate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const key = apiKeyInput.trim()
    if (!key) return
    sessionApiKey = key
    setAuthBusy(true)
    await loadDashboard()
    await loadGovernance()
    setApiKeyInput('')
    setAuthBusy(false)
  }

  const chooseExample = (key: keyof typeof examples) => {
    const example = examples[key]
    setPrompt(example.prompt)
    setTaskType(example.task_type)
    setQuality(example.quality)
    setExpectedAnswer(example.expected_answer)
    setRun(null)
    setExecutionStage(-1)
  }

  const runCora = async () => {
    const controller = new AbortController()
    runControllerRef.current = controller
    setBusy(true)
    setRun(null)
    setExecutionStage(0)
    setError(null)
    const progressTimer = window.setInterval(() => {
      setExecutionStage((current) => Math.min(current + 1, executionStages.length - 2))
    }, 260)
    try {
      const result = await api<RunResult>('/agent/run', {
        method: 'POST',
        signal: controller.signal,
        body: JSON.stringify({
          prompt,
          context: context || null,
          optimize_context: optimizeContext,
          task_type: taskType,
          expected_answer: expectedAnswer,
          constraints: {
            quality_threshold: quality,
            max_cost_usd: maxCost,
            max_latency_ms: maxLatency,
            output_format: outputFormat,
            max_output_tokens: maxOutputTokens,
          },
        }),
      })
      setRun(result)
      setExecutionStage(executionStages.length - 1)
      setSummary(await api<Summary>('/dashboard/summary'))
      void loadGovernance()
    } catch (requestError) {
      if (requestError instanceof DOMException && requestError.name === 'AbortError') {
        setError('Request cancelled before CORA returned a verified response. Incurred cost is unavailable; no response is considered safe to use.')
      } else {
        setError('CORA could not complete the request. Incurred cost is unavailable and no response is considered verified. Check the service, then retry.')
      }
      setExecutionStage(-1)
    } finally {
      window.clearInterval(progressTimer)
      runControllerRef.current = null
      setBusy(false)
    }
  }

  const resetPlayground = () => {
    runControllerRef.current?.abort()
    setPrompt(examples.easy.prompt)
    setContext('')
    setOptimizeContext(false)
    setTaskType(examples.easy.task_type)
    setExpectedAnswer(examples.easy.expected_answer)
    setQuality(examples.easy.quality)
    setMaxCost(0.05)
    setMaxLatency(10000)
    setMaxOutputTokens(160)
    setOutputFormat('text')
    setRun(null)
    setExecutionStage(-1)
    setError(null)
  }

  const copyIntegrationSnippet = async (name: keyof typeof integrationSnippets) => {
    try {
      await navigator.clipboard.writeText(integrationSnippets[name])
      setCopiedSnippet(name)
      window.setTimeout(() => setCopiedSnippet((current) => current === name ? null : current), 1800)
    } catch {
      setError('The code example could not be copied. Select the example text and copy it manually.')
    }
  }

  const runContextOptimization = async () => {
    setOptimizationBusy(true)
    setError(null)
    try {
      const optimized = await api<{
        plan: { selected_level: string; estimated_information_risk: number; skip_reason: string | null }
        result: ContextOptimization
      }>('/optimize', {
        method: 'POST',
        body: JSON.stringify({
          content: optimizationInput,
          prompt: 'Summarize this context safely',
          task_type: 'summarization',
          optimization_mode: 'balanced',
        }),
      })
      setOptimizationResult({
        ...optimized.result,
        compression_level: optimized.plan.selected_level,
        estimated_information_risk: optimized.plan.estimated_information_risk,
        skip_reason: optimized.plan.skip_reason,
      })
    } catch {
      setError('Context optimization could not reach CORA.')
    } finally {
      setOptimizationBusy(false)
    }
  }

  const tabs: { id: Tab; label: string; icon: typeof Activity }[] = [
    { id: 'overview', label: 'Overview', icon: Activity },
    { id: 'playground', label: 'Playground', icon: Play },
    { id: 'context', label: 'Context', icon: Minimize2 },
    { id: 'benchmark', label: 'Benchmark', icon: BarChart3 },
    { id: 'models', label: 'Integrations', icon: Server },
    { id: 'governance', label: 'Governance', icon: ShieldCheck },
    { id: 'diagnostics', label: 'Trust & plugins', icon: Layers3 },
    { id: 'about', label: 'About CORA', icon: Info },
  ]

  const selectTab = (nextTab: Tab) => {
    setTab(nextTab)
    window.history.replaceState(null, '', `/app#${nextTab}`)
    if (!isMobileNav) return
    setMobileNavOpen(false)
    window.requestAnimationFrame(() => document.getElementById('main-content')?.focus())
  }

  const handleMobileNavKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (!isMobileNav || !mobileNavOpen) return
    if (event.key === 'Escape') {
      event.preventDefault()
      setMobileNavOpen(false)
      window.requestAnimationFrame(() => mobileNavTriggerRef.current?.focus())
      return
    }
    if (event.key !== 'Tab') return
    const controls = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('button[role="tab"]'))
    const first = controls[0]
    const last = controls.at(-1)
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault()
      last?.focus()
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault()
      first?.focus()
    }
  }

  const moveTabFocus = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return
    event.preventDefault()
    const targetIndex = event.key === 'Home'
      ? 0
      : event.key === 'End'
        ? tabs.length - 1
        : (index + (event.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length
    const nextTab = tabs[targetIndex].id
    setTab(nextTab)
    window.requestAnimationFrame(() => document.getElementById(`tab-${nextTab}`)?.focus())
  }

  const selectedCompressionRate = optimizationBenchmark.find((item) => item.strategy === 'full_cora')
  const largeOnlyBenchmark = optimizationBenchmark.find((item) => item.strategy === 'large_original')
  const measuredCompressionRate = selectedCompressionRate && largeOnlyBenchmark && largeOnlyBenchmark.total_tokens > 0
    ? Math.max(0, (largeOnlyBenchmark.total_tokens - selectedCompressionRate.total_tokens) / largeOnlyBenchmark.total_tokens * 100)
    : null
  const roiGrossReduction = monthlySpend * (eligibleTraffic / 100) * (compressionRate / 100)
  const roiVerificationCost = monthlySpend * (eligibleTraffic / 100) * (verificationOverhead / 100)
  const roiNetEstimate = roiGrossReduction - roiVerificationCost
  const coraBenchmark = benchmark.find((item) => item.strategy === 'cora')
  const baselineBenchmark = benchmark.find((item) => item.strategy === 'large_only')
  const qualityDelta = coraBenchmark && baselineBenchmark ? (coraBenchmark.average_quality - baselineBenchmark.average_quality) * 100 : null
  const verifiedSavingsEligible = summary.completed_requests > 0
    && summary.baseline_estimated_cost_usd > summary.total_estimated_cost_usd
    && supersetEvidence?.metrics.quality_regression_gate.claim_suppressed === false
  const benchmarkPeriod = benchmarkMeta.frozenAt ? `Frozen ${benchmarkMeta.frozenAt}` : 'Current runtime session'
  const fullCoraOptimization = optimizationBenchmark.find((item) => item.strategy === 'full_cora')
  const artifactSavings = supersetEvidence && supersetEvidence.metrics.primary_cost_per_verified_success.large_original_usd > 0
    ? (supersetEvidence.metrics.primary_cost_per_verified_success.large_original_usd - supersetEvidence.metrics.primary_cost_per_verified_success.full_cora_usd) / supersetEvidence.metrics.primary_cost_per_verified_success.large_original_usd * 100
    : null
  const modelFilterDetail = run?.trace.find((event) => event.state === 'MODELS_FILTERED')?.detail
  const qualityPreflightApplied = modelFilterDetail?.includes('simulated quality') ?? false

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Skip to main content</a>
      {authRequired && (
        <div className="auth-gate" role="dialog" aria-modal="true" aria-labelledby="auth-title">
          <form className="auth-panel" onSubmit={(event) => void authenticate(event)}>
            <div className="auth-mark"><ShieldCheck size={24} /></div>
            <p className="eyebrow">Protected deployment</p>
            <h1 id="auth-title">Sign in to CORA</h1>
            <p>Enter the administrator API key. It remains only in this browser tab's memory.</p>
            <label htmlFor="api-key">API key</label>
            <input
              id="api-key"
              type="password"
              value={apiKeyInput}
              onChange={(event) => setApiKeyInput(event.target.value)}
              autoComplete="off"
              autoFocus
              required
            />
            <button className="primary" type="submit" disabled={authBusy || !apiKeyInput.trim()}>
              <ShieldCheck size={17} /> {authBusy ? 'Verifying...' : 'Sign in'}
            </button>
          </form>
        </div>
      )}
      <header className="topbar">
        <div className="brand-lockup">
          <div className="brand-mark"><GitBranch size={21} /></div>
          <div><strong>CORA</strong><span>Cost-Optimized Response Agent</span></div>
        </div>
        <div className="topbar-status">
          {health && !health.demo_data ? (
            <span className="demo-badge live"><Sparkles size={14} /> Live • {health.mode}</span>
          ) : (
            <span className="demo-badge"><Sparkles size={14} /> Simulated demo data</span>
          )}
          <span className="health"><i /> {health?.provider_healthy === false ? 'Provider unavailable' : 'Providers healthy'}</span>
          <a className="site-link" href="/" aria-label="Return to CORA public site"><Globe2 size={14} /><span>Public site</span></a>
          <a className="judge-link" href="/demo" aria-label="Open judge proof"><span>Judge proof</span><ArrowRight size={14} /></a>
          <button ref={mobileNavTriggerRef} className="mobile-nav-toggle" type="button" aria-label={mobileNavOpen ? 'Close navigation' : 'Open navigation'} aria-expanded={mobileNavOpen} aria-controls="product-navigation" onClick={() => setMobileNavOpen((open) => !open)}>
            {mobileNavOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>
      </header>

      {mobileNavOpen && <button className="mobile-nav-backdrop" type="button" aria-label="Close navigation" onClick={() => setMobileNavOpen(false)} />}
      <nav id="product-navigation" className={`tabs ${mobileNavOpen ? 'mobile-open' : ''}`} aria-label="Dashboard views" aria-hidden={isMobileNav && !mobileNavOpen} role="tablist" onKeyDown={handleMobileNavKeyDown}>
        {tabs.map(({ id, label, icon: Icon }, index) => (
          <button id={`tab-${id}`} type="button" role="tab" aria-selected={tab === id} aria-controls="view-panel" tabIndex={isMobileNav && !mobileNavOpen ? -1 : tab === id ? 0 : -1} className={tab === id ? 'active' : ''} onClick={() => selectTab(id)} onKeyDown={(event) => moveTabFocus(event, index)} key={id}>
            <Icon size={16} /> {label}
          </button>
        ))}
      </nav>

      <main id="main-content" role="tabpanel" aria-labelledby={`tab-${tab}`} tabIndex={-1}>
        <div className="sr-status" aria-live="polite">{loading ? 'Loading CORA evidence and diagnostics.' : error ? 'CORA data loading failed.' : 'CORA evidence and diagnostics loaded.'}</div>
        {error && <div className="notice" role="alert"><Activity size={17} /><span>{error}</span><button onClick={() => void loadDashboard()}><RefreshCw size={15} /> Retry</button></div>}

        {tab === 'overview' && (
          <>
            <section className="overview-heading" aria-labelledby="overview-title">
              <div className="hero-copy">
                <p className="eyebrow">CORA · Verified inference control plane</p>
                <h1 id="overview-title"><span>CORA</span>Lower AI cost. Preserve verified quality.</h1>
                <p className="hero-summary">CORA removes known quality failures before execution, selects the lowest-cost feasible path, verifies the result, and escalates only when new evidence requires it.</p>
                <p className="hero-evidence-note"><Sparkles size={14} /> Mock-mode cost, quality, token, and latency values are simulated demo data.</p>
                <div className="hero-actions">
                  <a className="primary" href="/demo"><Play size={17} /> Run 3-minute proof</a>
                  <button className="secondary-action" type="button" onClick={() => setTab('playground')}><Play size={17} /> Try the playground</button>
                  <button className="text-action" type="button" onClick={() => setTab('benchmark')}><BarChart3 size={15} /> Explore benchmark</button>
                  <button className="text-action" type="button" onClick={() => setTab('about')}>View architecture</button>
                </div>
              </div>
              <div className="hero-trace" aria-label="Latest real CORA trace preview">
                <div className="hero-trace-head"><span>Runtime evidence</span><b>{loading ? 'Loading' : summary.recent_runs.length > 0 ? 'Latest persisted run' : 'Artifact preview'}</b></div>
                {loading ? <div className="trace-skeleton" aria-hidden="true"><i /><i /><i /></div> : summary.recent_runs[0] ? (
                  <ol>
                    <li><span>01</span><div><strong>Profile</strong><small>{summary.recent_runs[0].task_type.replaceAll('_', ' ')}</small></div></li>
                    <li><span>02</span><div><strong>Route</strong><small>{summary.recent_runs[0].selected_model ?? 'No eligible model'}</small></div></li>
                    <li><span>03</span><div><strong>Verify</strong><small>{summary.recent_runs[0].status} · quality {percent(summary.recent_runs[0].quality_score * 100)}</small></div></li>
                    <li><span>04</span><div><strong>Account</strong><small>{money(summary.recent_runs[0].estimated_cost_usd)} · {summary.recent_runs[0].latency_ms} ms</small></div></li>
                  </ol>
                ) : (
                  <ol>
                    <li><span>01</span><div><strong>Request enters</strong><small>Prompt, context, quality, and budget</small></div></li>
                    <li><span>02</span><div><strong>Protect & optimize</strong><small>Critical context remains available</small></div></li>
                    <li><span>03</span><div><strong>Compare plans</strong><small>Cost, capability, latency, and fallback</small></div></li>
                    <li><span>04</span><div><strong>Select & execute</strong><small>Lowest-cost eligible model</small></div></li>
                    <li><span>05</span><div><strong>Verify or escalate</strong><small>{supersetEvidence?.metrics.quality_regression_gate.status ?? 'Evidence unavailable'}</small></div></li>
                    <li><span>06</span><div><strong>Verified response</strong><small>Every attempt accounted for</small></div></li>
                  </ol>
                )}
                <p>Source: {summary.recent_runs[0] ? `run ${summary.recent_runs[0].run_id.slice(0, 8)}` : supersetEvidence ? `${supersetEvidence.artifact_id} v${supersetEvidence.artifact_version}` : 'unavailable'}</p>
              </div>
            </section>

            <section className="judge-overview" aria-label="CORA optimize route verify workflow">
              <article><span>01</span><strong>Optimize</strong><p>Inspect context and compact only when evidence risk permits.</p></article>
              <article><span>02</span><strong>Route feasible work</strong><p>Skip tiers already known to miss policy, then price the feasible paths.</p></article>
              <article><span>03</span><strong>Verify</strong><p>Apply deterministic gates, then escalate or suppress the claim.</p></article>
              <article><span>04</span><strong>Account</strong><p>Include successful, failed, retried, verification, and recovery costs.</p></article>
            </section>

            <section className="efficiency-proof" aria-labelledby="efficiency-proof-title">
              <header><div><p className="eyebrow">Pre-execution efficiency</p><h2 id="efficiency-proof-title">Do not pay for a result already known to fail.</h2></div><span><ShieldCheck size={15} /> Active in normal mock routing</span></header>
              <p>CORA applies the governed quality floor before generation. These deterministic demo bands remove guaranteed misses; evidence-dependent failures still use verified fallback.</p>
              <div>{qualityEligibilityBands.map((band) => <article key={band.range}><small>Quality target</small><strong>{band.range}</strong><b>{band.route}</b><span>{band.detail}</span></article>)}</div>
            </section>

            <section className="proof-strip" aria-label="Live proof artifact preview">
              <div><span>{supersetEvidence?.evidence_type.replaceAll('_', ' ') ?? 'Evidence loading'}</span><strong>{supersetEvidence ? (supersetEvidence.metrics.quality_regression_gate.claim_suppressed ? 'Quality claim suppressed' : 'Quality gate passed') : 'Artifact unavailable'}</strong></div>
              <p>{supersetEvidence ? `${money(supersetEvidence.metrics.primary_cost_per_verified_success.large_original_usd)} baseline vs ${money(supersetEvidence.metrics.primary_cost_per_verified_success.full_cora_usd)} CORA cost per verified success.` : 'No benchmark artifact is currently available.'}</p>
              <code>{supersetEvidence ? `${supersetEvidence.artifact_id} · v${supersetEvidence.artifact_version}` : 'No artifact ID'}</code>
            </section>

            <section className="metric-grid" aria-label="CORA performance summary">
              <Metric icon={ShieldCheck} label="Verified requests" value={summary.completed_requests.toLocaleString()} detail={`${summary.total_requests.toLocaleString()} total requests`} definition="Requests that completed all mandatory verification gates." evidence="Persisted dashboard telemetry" period="Current runtime session" tone="green" loading={loading} />
              <Metric icon={CircleDollarSign} label="Baseline cost" value={money(summary.baseline_estimated_cost_usd)} detail="Successful-run premium baseline" definition="Estimated cost of the configured premium baseline for comparable successful requests." evidence="Dashboard baseline comparison" period="Current runtime session" tone="blue" loading={loading} />
              <Metric icon={CircleDollarSign} label="CORA cost" value={money(summary.total_estimated_cost_usd)} detail="All attempts included" definition="Estimated total across successful, failed, retried, and escalated attempts." evidence="Persisted attempt accounting" period="Current runtime session" tone="blue" loading={loading} />
              <Metric icon={Zap} label="Verified savings" value={verifiedSavingsEligible ? percent(summary.estimated_cost_savings_percent) : 'Unavailable'} detail={verifiedSavingsEligible ? `${money(summary.baseline_estimated_cost_usd - summary.total_estimated_cost_usd)} below baseline` : 'Suppressed until quality and cost gates pass'} definition="Positive cost difference shown only when verified requests exist, CORA costs less, and the quality claim is eligible." evidence={supersetEvidence?.artifact_id ?? 'Artifact unavailable'} period={benchmarkPeriod} tone={verifiedSavingsEligible ? 'green' : 'amber'} loading={loading} unavailable={!verifiedSavingsEligible} />
              <Metric icon={Gauge} label="Success rate" value={summary.total_requests > 0 ? percent(summary.completed_requests / summary.total_requests * 100) : 'Unavailable'} detail={`${summary.failed_requests} failed requests retained`} definition="Completed verified requests divided by all requests, including failures." evidence="Persisted dashboard telemetry" period="Current runtime session" tone="green" loading={loading} unavailable={summary.total_requests === 0} />
              <Metric icon={Activity} label="Quality delta" value={qualityDelta === null ? 'Unavailable' : `${qualityDelta >= 0 ? '+' : ''}${qualityDelta.toFixed(1)} pp`} detail="CORA vs large-only benchmark" definition="Difference in average evaluated quality between CORA and the large-only benchmark strategy." evidence={benchmarkMeta.evidenceType.replaceAll('_', ' ')} period={benchmarkPeriod} tone={qualityDelta !== null && qualityDelta < 0 ? 'coral' : 'blue'} loading={loading} unavailable={qualityDelta === null} />
              <Metric icon={GitBranch} label="Escalation" value={percent(summary.escalation_rate * 100)} detail={`${percent(summary.first_attempt_success_rate * 100)} first-attempt success`} definition="Share of requests requiring a higher capability route after an initial attempt." evidence="Persisted attempt telemetry" period="Current runtime session" tone="amber" loading={loading} />
              <Metric icon={Minimize2} label="Token reduction" value={summary.baseline_tokens > 0 ? percent(summary.token_savings_percent) : 'Unavailable'} detail={`${summary.total_tokens.toLocaleString()} vs ${summary.baseline_tokens.toLocaleString()} baseline tokens`} definition="Estimated token-volume difference against the successful-run baseline." evidence="Provider-reported or estimated tokens" period="Current runtime session" tone="blue" loading={loading} unavailable={summary.baseline_tokens === 0} />
            </section>

            <section className="content-band vscode-agent-band" aria-label="CORA in VS Code">
              <div className="vscode-agent-copy">
                <p className="eyebrow">CORA in VS Code</p>
                <h2 id="vscode-agent-title">Route verified AI work without leaving your editor.</h2>
                <p>Select the workspace CORA agent in GitHub Copilot Chat. Your request is sent through CORA's MCP server, where the same routing, verification, escalation, and all-attempt accounting policies apply.</p>
                <ol>
                  <li><span>1</span><div><strong>Select CORA</strong><small>Choose CORA from the agent picker.</small></div></li>
                  <li><span>2</span><div><strong>Ask normally</strong><small>Describe the task without learning routing syntax.</small></div></li>
                  <li><span>3</span><div><strong>Review the evidence</strong><small>See the answer, selected model, verification, tokens, cost, and trace.</small></div></li>
                </ol>
                <button className="text-action" type="button" onClick={() => setTab('models')}>View MCP integration <ChevronRight size={16} /></button>
                <p className="vscode-evidence-note"><Info size={14} /> VS Code Copilot host-model usage is outside CORA telemetry and excluded from provider savings calculations.</p>
              </div>
              <div className="vscode-agent-preview" role="img" aria-label="Interaction preview showing CORA selected in the VS Code Copilot agent picker">
                <div className="vscode-preview-bar"><span /><span /><span /><strong>Visual Studio Code</strong></div>
                <div className="vscode-preview-body">
                  <div className="vscode-prompt-line">Route this request with verified quality and show the complete cost.</div>
                  <div className="vscode-agent-menu" aria-hidden="true">
                    <span>Agent</span>
                    <span>Ask</span>
                    <span>Plan</span>
                    <strong><Bot size={17} /> CORA <Check size={16} /></strong>
                    <span>Configure Custom Agents...</span>
                  </div>
                  <div className="vscode-agent-description">
                    <GitBranch size={22} />
                    <p>Use CORA to exclude known quality misses, route to the least expensive feasible model, verify responses, and compare complete token and inference costs.</p>
                  </div>
                  <div className="vscode-composer-bar"><span><Bot size={15} /> Agent</span><b>CORA</b><span>High</span></div>
                </div>
                <div className="vscode-status-line"><span>Local</span><strong>Agent configured through MCP</strong></div>
              </div>
            </section>

            <section className="content-band roi-section" aria-labelledby="roi-title">
              <div className="roi-copy">
                <p className="eyebrow">Transparent planning estimate</p>
                <h2 id="roi-title">Model the eligible opportunity.</h2>
                <p>Adjust every assumption. This estimate applies token-volume reduction only to eligible traffic, then subtracts verification overhead. It is not a provider invoice or guaranteed saving.</p>
                {measuredCompressionRate !== null && <button type="button" className="text-action" onClick={() => setCompressionRate(Number(measuredCompressionRate.toFixed(1)))}>Use measured simulated rate: {percent(measuredCompressionRate)}</button>}
              </div>
              <div className="roi-calculator">
                <div className="roi-controls">
                  <label htmlFor="monthly-spend">Monthly AI spend (USD)<input id="monthly-spend" type="number" min="0" step="100" value={monthlySpend} aria-invalid={monthlySpend < 0} onChange={(event) => setMonthlySpend(Math.max(0, Number(event.target.value)))} /></label>
                  <label htmlFor="eligible-traffic">Eligible traffic (%)<input id="eligible-traffic" type="number" min="0" max="100" step="1" value={eligibleTraffic} aria-invalid={eligibleTraffic < 0 || eligibleTraffic > 100} onChange={(event) => setEligibleTraffic(Math.min(100, Math.max(0, Number(event.target.value))))} /></label>
                  <label htmlFor="compression-rate">Token reduction (%)<input id="compression-rate" type="number" min="0" max="100" step="1" value={compressionRate} aria-invalid={compressionRate < 0 || compressionRate > 100} onChange={(event) => setCompressionRate(Math.min(100, Math.max(0, Number(event.target.value))))} /></label>
                  <label htmlFor="verification-overhead">Verification overhead (%)<input id="verification-overhead" type="number" min="0" max="100" step="1" value={verificationOverhead} aria-invalid={verificationOverhead < 0 || verificationOverhead > 100} onChange={(event) => setVerificationOverhead(Math.min(100, Math.max(0, Number(event.target.value))))} /></label>
                </div>
                <div className={`roi-output ${roiNetEstimate < 0 ? 'negative' : ''}`} aria-live="polite">
                  <Calculator size={20} />
                  <span>Monthly simulated estimate</span>
                  <strong>{roiNetEstimate >= 0 ? money(roiNetEstimate) : `-${money(Math.abs(roiNetEstimate))}`}</strong>
                  <small>{money(roiGrossReduction)} gross reduction − {money(roiVerificationCost)} verification overhead</small>
                </div>
              </div>
            </section>

            <section className="content-band comparison-section" aria-labelledby="comparison-title">
              <div id="comparison-title"><SectionTitle kicker="Conceptual comparison" title="Govern the path, not just the endpoint." /></div>
              <div className="comparison-grid">
                <article><span>Default premium</span><strong>One model for every request</strong><p>Simple integration, but routine work can consume frontier-priced capacity.</p><small>Quality policy: application owned</small></article>
                <article><span>Static routing</span><strong>Rules choose a fixed tier</strong><p>Lower initial cost, with limited evidence about whether the selected output is sufficient.</p><small>Recovery: rule dependent</small></article>
                <article className="featured"><span>CORA adaptive</span><strong>Optimize, route, verify, account</strong><p>Select by expected path cost, enforce quality gates, and retain every attempt in telemetry.</p><small>Claims: suppressed when evidence fails</small></article>
              </div>
            </section>

            <section className="content-band trust-integration" aria-label="Trust and integration">
              <div><SectionTitle kicker="Trust boundary" title="Evidence before claims." /><p>Deterministic verification, audit integrity, explicit provenance, and disclosed simulated data keep the dashboard honest.</p><button type="button" className="text-action" onClick={() => setTab('diagnostics')}>Inspect trust controls <ChevronRight size={16} /></button></div>
              <div><SectionTitle kicker="Integration" title="Keep the client contract." /><p>Use OpenAI-compatible request shapes through <code>/v1/chat/completions</code> or call the provider-neutral CORA API directly.</p><button type="button" className="text-action" onClick={() => setTab('governance')}>View integration details <ChevronRight size={16} /></button></div>
            </section>

            <section className="content-band split-band">
              <div>
                <SectionTitle kicker="Strategy comparison" title="Quality retained. Waste removed." />
                <div className="chart-frame">
                  <Suspense fallback={<div className="chart-loading" role="status">Loading strategy chart</div>}>
                    <StrategyComparisonChart data={benchmark.map((row) => ({ strategy: row.strategy, estimated_cost_usd: row.total_estimated_cost_usd ?? row.estimated_cost_usd, success_rate: row.success_rate }))} />
                  </Suspense>
                  <table className="sr-only">
                    <caption>Strategy comparison data shown in the chart</caption>
                    <thead><tr><th>Strategy</th><th>Estimated cost</th><th>Success rate</th></tr></thead>
                    <tbody>{benchmark.map((row) => <tr key={row.strategy}><th scope="row">{row.label || row.strategy.replaceAll('_', ' ')}</th><td>{money(row.total_estimated_cost_usd ?? row.estimated_cost_usd)}</td><td>{percent(row.success_rate * 100)}</td></tr>)}</tbody>
                  </table>
                </div>
              </div>
              <div className="decision-panel">
                <p className="eyebrow">Routing principle</p>
                <h2>Least expensive quality-feasible path</h2>
                <p>CORA removes deterministic policy misses first, then minimizes expected path cost across the remaining capability, latency, and budget constraints.</p>
                <div className="formula">quality-feasible tiers → initial cost + failure probability × escalation cost</div>
                <button className="text-action" onClick={() => setTab('benchmark')}>Inspect the benchmark <ChevronRight size={16} /></button>
              </div>
            </section>

            <section className="content-band">
              <SectionTitle kicker="Workload profiles" title="Different requests deserve different routes." />
              <div className="profile-table">
                <div className="table-row table-head"><span>Request profile</span><span>Typical need</span><span>CORA behavior</span></div>
                <div className="table-row"><strong>Fast operational</strong><span>Classification, grammar, extraction</span><span className="route small">Lowest feasible tier</span></div>
                <div className="table-row"><strong>Quality-scored</strong><span>Rewriting, summarization, ad quality</span><span className="route medium">Preflight quality</span></div>
                <div className="table-row"><strong>Risk-sensitive</strong><span>Policy, claims, evidence</span><span className="route large">Strict gates</span></div>
              </div>
            </section>

            <section className="content-band analytics-split">
              <div>
                <SectionTitle kicker="Model utilization" title="Final selections by model." />
                <div className="distribution-list">
                  {Object.entries(summary.model_selection_distribution).length === 0 ? <p>No routed requests yet.</p> : Object.entries(summary.model_selection_distribution).map(([model, count]) => <div key={model}><span>{model}</span><strong>{count}</strong><i style={{ width: `${Math.max(8, count / Math.max(1, summary.total_requests) * 100)}%` }} /></div>)}
                </div>
              </div>
              <div>
                <SectionTitle kicker="Recent decisions" title="Latest routing outcomes." />
                <div className="recent-list">
                  {summary.recent_runs.length === 0 ? <p>No persisted runs yet.</p> : summary.recent_runs.slice(0, 5).map((item) => <article key={item.run_id}><div><strong>{item.prompt_preview}</strong><span>{item.task_type.replace('_', ' ')} · {item.cache_hit ? 'cache hit' : item.selected_model ?? 'no model'}</span></div><div><b className={item.status === 'COMPLETED' ? 'status-pass' : 'status-fail'}>{item.status}</b><span>{money(item.estimated_cost_usd)} · {item.latency_ms} ms</span></div></article>)}
                </div>
              </div>
            </section>

            <section className="content-band">
              <SectionTitle kicker="Task performance" title="Quality and economics by workload." />
              <div className="task-performance-grid">
                {Object.entries(summary.performance_by_task_type).map(([task, values]) => <article key={task}><strong>{task.replace('_', ' ')}</strong><span>{values.requests} runs</span><dl><div><dt>Success</dt><dd>{percent(values.success_rate * 100)}</dd></div><div><dt>Quality</dt><dd>{percent(values.average_quality * 100)}</dd></div><div><dt>Cost</dt><dd>{money(values.estimated_cost_usd)}</dd></div></dl></article>)}
              </div>
            </section>
          </>
        )}

        {tab === 'playground' && (
          <section className="workspace-grid">
            <div className="composer">
              <SectionTitle kicker="Playground" title="Route a request through CORA." />
              <p className="composer-intro">Start with an example or edit the request. CORA will filter known misses, choose, verify, and account for the complete path.</p>
              <div className="example-row" role="group" aria-label="Example tasks">
                <button onClick={() => chooseExample('easy')}>Easy: small succeeds</button>
                <button onClick={() => chooseExample('hard')}>Hard: automatic escalation</button>
              </div>
              <label>Prompt<textarea value={prompt} onChange={(event) => setPrompt(event.target.value)} rows={7} /></label>
              <label>Optional context<textarea value={context} onChange={(event) => setContext(event.target.value)} rows={4} placeholder="Paste grounding evidence or source material" /></label>
              <label className="context-toggle"><input type="checkbox" checked={optimizeContext} onChange={(event) => setOptimizeContext(event.target.checked)} /><span><strong>Optimize context locally</strong><small>Content-aware compaction with reversible originals and estimated token metrics</small></span></label>
              <details className="advanced-settings">
                <summary><SlidersHorizontal size={17} /><span><strong>Advanced settings</strong><small>Quality, budget, latency, and output controls</small></span></summary>
                <div className="advanced-settings-content">
                  <div className="control-grid">
                    <label>Output format<select value={outputFormat} onChange={(event) => setOutputFormat(event.target.value)}><option value="text">Text</option><option value="json">JSON</option><option value="markdown">Markdown</option></select></label>
                    <label>Maximum cost (USD)<input type="number" min="0.000001" max="10" step="0.001" value={maxCost} onChange={(event) => setMaxCost(Number(event.target.value))} /></label>
                    <label>Latency target (ms)<input type="number" min="1" max="120000" step="100" value={maxLatency} onChange={(event) => setMaxLatency(Number(event.target.value))} /></label>
                    <label>Output-token cap<input type="number" min="1" max="8192" step="16" value={maxOutputTokens} onChange={(event) => setMaxOutputTokens(Number(event.target.value))} /></label>
                  </div>
                  <label>Quality threshold <strong>{quality.toFixed(2)}</strong><input type="range" min="0.5" max="1" step="0.05" value={quality} onChange={(event) => setQuality(Number(event.target.value))} /></label>
                </div>
              </details>
              <div className="composer-actions">
                <button className="primary run-button" disabled={busy || !prompt.trim()} onClick={() => void runCora()}>{busy ? <RefreshCw className="spin" size={17} /> : <Play size={17} />} {busy ? 'Routing...' : 'Run with CORA'}</button>
                {busy ? <button className="secondary-action" type="button" onClick={() => runControllerRef.current?.abort()}><X size={17} /> Cancel</button> : <button className="secondary-action" type="button" onClick={resetPlayground}><RotateCcw size={17} /> Reset</button>}
              </div>
            </div>
            <div className="result-pane">
              <section className="execution-progress" aria-label="CORA execution progress" aria-live="polite">
                <div><span>Control loop</span><strong>{busy ? executionStages[Math.max(0, executionStage)] : run ? 'Verified path complete' : 'Ready to run'}</strong></div>
                <ol>{executionStages.map((stage, index) => <li key={stage} className={`${index <= executionStage ? 'reached' : ''} ${busy && index === executionStage ? 'active' : ''}`} aria-current={busy && index === executionStage ? 'step' : undefined}><span>{index + 1}</span>{stage}</li>)}</ol>
              </section>
              {!run ? <div className="empty-result"><Bot size={34} /><h2>{busy ? 'CORA is evaluating the path' : 'Ready for a verified run'}</h2><p>{busy ? 'The status above follows the same decision evidence returned by the API.' : 'Choose an example, adjust the prompt, and run. Advanced controls can stay closed.'}</p></div> : (
                <>
                  <div className="result-header"><div><p className="eyebrow">{run.status === 'COMPLETED' ? 'Evaluated response' : 'No verified response'}</p><h2>{run.status}</h2></div><span className={run.status === 'COMPLETED' ? 'pass-pill' : 'fail-pill'}>{run.status === 'COMPLETED' ? <Check size={15} /> : <Activity size={15} />} Quality {percent(run.quality_score * 100)}</span></div>
                  <pre>{JSON.stringify(run.answer, null, 2)}</pre>
                  <div className="run-stats">
                    <span><CircleDollarSign size={15} /> {money(run.estimated_cost_usd)}</span>
                    <span><Zap size={15} /> {run.total_input_tokens + run.total_output_tokens} tokens</span>
                    <span><Timer size={15} /> {run.latency_ms} ms</span>
                  </div>
                  <div className="source-badges" role="region" aria-label="Metric provenance">
                    {Object.entries({ context_tokens: run.context_optimization?.metric_source ?? 'estimated', ...run.metric_sources }).map(([metric, source]) => <span key={metric}>{metric.replaceAll('_', ' ')}: {metricSourceLabel(source)}</span>)}
                  </div>
                  {run.baseline_comparison && <div className="baseline-comparison" aria-label="Baseline and CORA comparison"><div><small>Premium baseline · {run.baseline_comparison.model_id}</small><strong>{money(run.baseline_comparison.estimated_cost_usd)}</strong><span>{run.baseline_comparison.baseline_tokens} tokens</span></div><ArrowRight size={18} /><div><small>CORA · all attempts</small><strong>{money(run.baseline_comparison.cora_cost_usd)}</strong><span>{run.baseline_comparison.cora_tokens} tokens</span></div><div className="comparison-outcome"><small>Estimated difference</small><strong>{money(run.baseline_comparison.estimated_savings_usd)}</strong><span>{percent(run.baseline_comparison.estimated_savings_percent)} cost · {percent(run.baseline_comparison.token_savings_percent)} tokens</span></div></div>}
                  {run.baseline_comparison && (() => {
                    const tokenDelta = run.baseline_comparison.baseline_tokens - run.baseline_comparison.cora_tokens
                    const tokenTrend = tokenDelta > 0 ? 'saved' : tokenDelta < 0 ? 'added' : 'matched'
                    const tokenHeading = tokenTrend === 'saved'
                      ? 'CORA used fewer tokens.'
                      : tokenTrend === 'added'
                        ? 'CORA used additional tokens.'
                        : 'CORA matched baseline token usage.'
                    const tokenResultLabel = tokenTrend === 'saved'
                      ? 'Tokens saved'
                      : tokenTrend === 'added'
                        ? 'Additional tokens'
                        : 'Token difference'
                    const tokenResultDetail = tokenTrend === 'matched'
                      ? 'Same token volume as baseline'
                      : `${Math.abs(run.baseline_comparison.token_savings_percent).toFixed(1)}% ${tokenTrend === 'saved' ? 'below' : 'above'} baseline`
                    const providerReported = run.attempts.length > 0 && run.attempts.every((attempt) => attempt.token_source === 'provider_reported')
                    const source = providerReported ? 'Provider-reported usage' : metricSourceLabel(run.metric_sources.tokens ?? 'estimated')
                    return <section className={`token-impact ${tokenTrend}`} aria-label="Per-request token usage">
                      <header><div><p className="eyebrow">Per-request token usage</p><h3>{tokenHeading}</h3></div><span>{source}</span></header>
                      <div className="token-impact-grid">
                        <div><small>Premium-model baseline</small><strong>{run.baseline_comparison.baseline_tokens.toLocaleString()}</strong><span>Counterfactual tokens</span></div>
                        <ArrowRight size={18} aria-hidden="true" />
                        <div><small>CORA total</small><strong>{run.baseline_comparison.cora_tokens.toLocaleString()}</strong><span>All attempts included</span></div>
                        <div className="token-impact-result"><small>{tokenResultLabel}</small><strong>{Math.abs(tokenDelta).toLocaleString()}</strong><span>{tokenResultDetail}</span></div>
                      </div>
                      <p>{providerReported ? 'CORA consumption is provider-reported. The premium-model baseline remains a counterfactual comparison.' : `${source}. The premium-model baseline is counterfactual; CORA usage includes successful, failed, retried, and escalated attempts.`}</p>
                    </section>
                  })()}
                  {run.context_optimization && <div className="optimization-line"><Minimize2 size={16} /><div><strong>{percent(run.context_optimization.estimated_reduction_percent)} estimated context reduction</strong><span>{run.context_optimization.original_estimated_tokens} → {run.context_optimization.optimized_estimated_tokens} estimated tokens · {run.context_optimization.method.replaceAll('_', ' ')} · {run.context_optimization.compression_level ?? 'balanced'} · risk {percent((run.context_optimization.estimated_information_risk ?? 0) * 100)}</span></div></div>}
                  <section className="decision-inspector" aria-label="Decision inspector">
                  <section className={`eligibility-panel ${qualityPreflightApplied ? 'guarded' : ''}`} aria-label="Pre-execution model eligibility">
                    <header><div><small>Pre-execution model eligibility</small><strong>{qualityPreflightApplied ? 'Known quality misses skipped' : 'Feasible tiers evaluated'}</strong></div><span>{run.attempts.length} provider {run.attempts.length === 1 ? 'call' : 'calls'}</span></header>
                    <p>{modelFilterDetail ?? 'Eligibility detail was not reported.'}</p>
                    <small>{qualityPreflightApplied ? 'Skipped tiers consumed zero provider tokens.' : 'Any retry shown below was triggered by observed verification or provider evidence.'}</small>
                  </section>
                  {run.execution_plan && <div className="plan-summary"><div><small>Execution plan</small><strong>{run.execution_plan.context_variant} context → {run.execution_plan.model_id}</strong></div><div><small>Output budget</small><strong>{run.execution_plan.max_output_tokens} tokens · {run.execution_plan.reasoning_effort}</strong></div><div><small>Expected success</small><strong>{percent(run.execution_plan.expected_success_probability * 100)}</strong></div><div><small>Expected cost / verified success</small><strong>{money(run.execution_plan.expected_cost_per_verified_success_usd)}</strong></div></div>}
                  {run.execution_plan && <section aria-label={`Selected plan: ${run.execution_plan.plan_id}`}><h3>Selected plan: {run.execution_plan.provider} / {run.execution_plan.model_id}</h3><p>Expected total cost {money(run.execution_plan.expected_total_cost_usd)} · Actual all-attempt cost {money(run.estimated_cost_usd)}</p><p>Verifier plan {(run.execution_plan.verification_strategy ?? []).join(' → ') || 'mandatory gates'} · Fallback sequence {(run.execution_plan.fallback_sequence ?? []).join(' → ') || 'none'}</p></section>}
                  <section aria-label="Restore, retry, and escalation actions"><h3>Recovery decisions</h3><div className="recovery-list">{run.recovery_actions.length === 0 ? <p>No recovery action was required.</p> : run.recovery_actions.map((action, index) => <article key={`${action.action}-${index}`}><strong>{action.action.replaceAll('_', ' ')}</strong><span>{action.attribution.replaceAll('_', ' ')} · {action.confidence} confidence · after attempt {action.parent_attempt}</span><p>{action.reason}</p></article>)}</div></section>
                  <section className="cost-decomposition" aria-label="All-attempt cost decomposition"><h3>All-attempt cost decomposition</h3><dl>{Object.entries(run.cost_breakdown).map(([component, value]) => <div key={component}><dt>{component.replaceAll('_', ' ')}</dt><dd>{money(value)}</dd></div>)}</dl>{run.status !== 'COMPLETED' && <p>No savings presentation for failed runs.</p>}</section>
                  <section aria-label="Attempts and verifier results"><h3>Decision timeline · run {run.run_id}</h3><div className="attempt-list">
                    {run.cache_hit ? <article><strong>Verified exact cache</strong><span>No provider call · source {run.cache_source_run_id?.slice(0, 8)}</span></article> : run.attempts.map((attempt) => <article key={attempt.attempt}><div><span className={`tier-dot ${attempt.tier}`} aria-hidden="true" /><span className="sr-only">{attempt.tier} tier</span><strong>{attempt.model_id}</strong></div><span>{attempt.context_variant} · {attempt.passed ? 'Passed' : 'Failed'} · {attempt.input_tokens + attempt.output_tokens} tokens · {money(attempt.estimated_cost_usd)}</span><div aria-label={`Verifier results for attempt ${attempt.attempt}`}>{attempt.verification.map((verification) => <p key={verification.evaluator}><strong>{verification.evaluator.replaceAll('_', ' ')}</strong> · {verification.deterministic ? 'deterministic' : 'evaluated'} · {verification.mandatory === false ? 'optional' : 'mandatory'} · {verification.passed ? 'passed' : 'failed'}</p>)}</div></article>)}
                  </div></section>
                  </section>
                  <h3 id="trace-explorer-title">Request trace explorer</h3>
                  <ol className="trace" aria-labelledby="trace-explorer-title">
                    {run.trace.map((event, index) => <li key={`${event.state}-${index}`} className={event.state === 'ESCALATING' || event.state === 'RECOVERING' ? 'escalation' : ''}><span>{event.state.replaceAll('_', ' ')}</span><p>{event.detail}</p></li>)}
                  </ol>
                </>
              )}
            </div>
          </section>
        )}

        {tab === 'context' && (
          <section className="content-band page-section context-page">
            <div className="context-heading">
              <div><p className="eyebrow">100% category coverage · foundation maturity</p><h1>Compress the payload. Govern the model.</h1><p>CORA covers every compared Headroom feature category, then adds adaptive routing and governance. Category coverage does not claim equal implementation depth or benchmark parity.</p></div>
              <span className="comparison-scope"><Info size={15} /> Architecture comparison · Headroom metrics are not CORA claims</span>
            </div>
            <div className="context-workbench">
              <div>
                <label>Original context<textarea value={optimizationInput} onChange={(event) => setOptimizationInput(event.target.value)} rows={14} /></label>
                <button className="primary" disabled={optimizationBusy || !optimizationInput.trim()} onClick={() => void runContextOptimization()}>{optimizationBusy ? <RefreshCw className="spin" size={17} /> : <Minimize2 size={17} />} Optimize locally</button>
              </div>
              <div className="optimized-output" aria-label={optimizationResult ? 'Context optimization decision' : undefined}>
                {!optimizationResult ? <div className="empty-result"><Minimize2 size={32} /><h2>No optimization result</h2><p>Run the current payload to inspect its content route and reduction.</p></div> : <><div className="optimization-metrics"><span><small>Detected</small><strong>{optimizationResult.content_type}</strong></span><span><small>Optimizer</small><strong>{optimizationResult.optimizer_id} v{optimizationResult.optimizer_version}</strong></span><span><small>Selected level</small><strong>{optimizationResult.compression_level}</strong></span><span><small>Information risk</small><strong>{percent((optimizationResult.estimated_information_risk ?? 0) * 100)}</strong></span><span><small>Decision</small><strong>{optimizationResult.changed ? 'Eligible' : optimizationResult.skip_reason ? 'Bypassed' : 'Not eligible'}</strong></span><span><small>Estimated tokens</small><strong>{optimizationResult.original_estimated_tokens} → {optimizationResult.optimized_estimated_tokens}</strong></span></div><pre>{optimizationResult.optimized_content}</pre><p className="context-disclaimer">{optimizationResult.metric_source.replaceAll('_', ' ')} token metric. {optimizationResult.reversible ? `The original is held locally for one hour under the ${optimizationResult.retrieval_policy.replaceAll('_', ' ')} retention policy.` : 'The metadata-only policy does not retain the original.'}</p></>}
              </div>
            </div>
            <section className="context-comparison" aria-labelledby="headroom-comparison-title">
              <div className="model-compare-heading"><div><p className="eyebrow">Headroom comparison</p><h2 id="headroom-comparison-title">Adjacent products, different centers of gravity.</h2><p>Headroom is a mature context compression layer. CORA is an inference governance and routing layer with a conservative compression subset.</p></div></div>
              <div className="model-comparison-table">
                <div className="context-comparison-row model-comparison-head"><span>Capability</span><span>Headroom</span><span>CORA today</span><span>Status</span></div>
                {headroomComparisons.map((item) => <div className="context-comparison-row" key={item.capability}><span data-label="Capability"><strong>{item.capability}</strong></span><span data-label="Headroom">{item.headroom}</span><span data-label="CORA today">{item.cora}</span><span data-label="Status"><b className={item.status === 'Gap' ? 'status-gap' : item.status === 'CORA differentiator' ? 'status-differentiator' : ''}>{item.status}</b></span></div>)}
              </div>
              <p className="model-comparison-disclaimer">Headroom capabilities and published benchmark figures come from its repository documentation as reviewed on September 17, 2026. CORA does not reproduce or claim those results.</p>
            </section>
          </section>
        )}

        {tab === 'benchmark' && (
          <section className="content-band page-section">
            <SectionTitle kicker="Model and strategy evaluation" title="Compare the model. Then compare the decision system." />
            <section className="benchmark-verdict" aria-label="Benchmark claim gate">
              <div className="benchmark-verdict-copy">
                <span><Sparkles size={14} /> {supersetEvidence?.evidence_type.replaceAll('_', ' ') ?? 'Evidence unavailable'}</span>
                <h2>{supersetEvidence ? (supersetEvidence.metrics.quality_regression_gate.claim_suppressed ? 'Savings claim suppressed' : 'Quality gate passed') : 'Benchmark evidence unavailable'}</h2>
                <p>{supersetEvidence?.metrics.quality_regression_gate.claim_suppressed === false ? 'The frozen benchmark retained every rejected attempt, paid for safe fallbacks, and finished within its preregistered quality floor.' : 'CORA does not present a savings result until the cost and quality evidence are both eligible.'}</p>
              </div>
              <div className="benchmark-verdict-number">
                <small>Modeled reduction</small>
                <strong>{artifactSavings !== null && supersetEvidence?.metrics.quality_regression_gate.claim_suppressed === false ? percent(artifactSavings) : 'Unavailable'}</strong>
                <span>Cost per verified success</span>
              </div>
              <dl>
                <div><dt>Premium baseline</dt><dd>{supersetEvidence ? money(supersetEvidence.metrics.primary_cost_per_verified_success.large_original_usd) : 'Unavailable'}</dd></div>
                <div><dt>Full CORA</dt><dd>{supersetEvidence ? money(supersetEvidence.metrics.primary_cost_per_verified_success.full_cora_usd) : 'Unavailable'}</dd></div>
                <div><dt>Quality fallbacks</dt><dd>{supersetEvidence?.metrics.quality_guard.fallback_count ?? 'Unavailable'}</dd></div>
                <div><dt>Evidence identity</dt><dd>{supersetEvidence ? `${supersetEvidence.dataset.id} v${supersetEvidence.dataset.version}` : 'Unavailable'}</dd></div>
              </dl>
            </section>
            <nav className="benchmark-nav" aria-label="Benchmark sections">
              <a href="#methodology">Method</a>
              <a href="#model-landscape">Model landscape</a>
              <a href="#proxy-panel">Proxy panel</a>
              <a href="#strategy-results">Strategies</a>
              <a href="#loss-evidence">Loss evidence</a>
              <a href="#case-results">Cases</a>
            </nav>
            <div className="methodology-banner" id="methodology">
              <span className={benchmarkMeta.evidenceType === 'live_azure' ? 'evidence-live' : 'evidence-simulated'}>{benchmarkMeta.evidenceType === 'live_azure' ? 'Live Azure evidence' : 'Deterministic scenario simulation'}</span>
              <p>{benchmarkMeta.methodology || 'Every strategy receives identical inputs, limits, and verifiers.'}</p>
              <small>{benchmarkMeta.fixtureCount} {benchmarkMeta.split} fixtures from {benchmarkMeta.totalFixtureCount} total · Frozen {benchmarkMeta.frozenAt || 'before reporting'} · Live runner {liveReadiness ? 'ready' : 'not configured'}</small>
            </div>
            <div className="runtime-policy-note"><ShieldCheck size={18} /><div><strong>Interactive efficiency guard is active.</strong><p>Normal mock requests skip tiers that cannot meet the configured rubric floor. Frozen fixture routes remain unchanged so published evidence stays reproducible.</p></div></div>
            <section className="frontier-section" aria-labelledby="frontier-title">
              <div className="model-compare-heading"><div><p className="eyebrow">Cost-quality frontier</p><h2 id="frontier-title">Inspect the tradeoff, not just the winner.</h2><p>Each point is an observed benchmark strategy. Lower cost and higher quality are preferable; pass status remains visible in the table.</p></div><span className="comparison-scope"><Info size={15} /> {benchmarkMeta.evidenceType.replaceAll('_', ' ')}</span></div>
              <div className="frontier-layout">
                <div className="frontier-chart" aria-hidden="true">
                  <Suspense fallback={<div className="chart-loading">Loading cost-quality frontier</div>}>
                    <CostQualityFrontier data={benchmark.map((row) => ({ name: row.label || row.strategy, cost: row.total_estimated_cost_usd ?? row.estimated_cost_usd, quality: row.average_quality * 100, requests: row.requests }))} />
                  </Suspense>
                </div>
                <div className="frontier-table-wrap">
                  <table className="frontier-table">
                    <caption>Semantic alternative for the cost-quality frontier</caption>
                    <thead><tr><th>Strategy</th><th>Cost</th><th>Quality</th><th>Status and reason</th></tr></thead>
                    <tbody>{benchmark.map((row) => <tr key={row.strategy}><th scope="row">{row.label || row.strategy.replaceAll('_', ' ')}</th><td>{money(row.total_estimated_cost_usd ?? row.estimated_cost_usd)}</td><td>{percent(row.average_quality * 100)}</td><td><span className={row.passed > 0 ? 'status-pass' : 'status-fail'}>{row.passed > 0 ? 'Observed · verified passes' : 'Rejected · no verified pass'}</span></td></tr>)}</tbody>
                  </table>
                </div>
              </div>
            </section>
            <section className="optimization-benchmark" aria-labelledby="optimization-benchmark-title">
              <div className="model-compare-heading"><div><p className="eyebrow">Joint optimization benchmark</p><h2 id="optimization-benchmark-title">Cost per verified success across four paired arms.</h2><p>Every arm uses the same frozen fixtures. Failed attempts remain in total cost; all values below are simulated demo data.</p></div><span className="comparison-scope"><Info size={15} /> Simulated demo data</span></div>
              <div className="optimization-arm-table">
                <div className="optimization-arm-row optimization-arm-head"><span>Arm</span><span>Success</span><span>Tokens</span><span>Total cost</span><span>Cost / verified success</span><span>Retry / restore</span></div>
                {optimizationBenchmark.map((row) => <div className={`optimization-arm-row ${row.strategy === 'full_cora' ? 'highlight' : ''}`} key={row.strategy}><strong>{row.label}</strong><span>{percent(row.success_rate * 100)}</span><span>{row.total_tokens.toLocaleString()}</span><span>{money(row.estimated_cost_usd)}</span><span>{row.cost_per_verified_success_usd === null ? 'No verified success' : money(row.cost_per_verified_success_usd)}</span><span>{percent(row.retry_rate * 100)} / {percent(row.restoration_rate * 100)}</span></div>)}
              </div>
            </section>
            <section className="model-landscape" id="model-landscape" aria-labelledby="model-landscape-title">
              <div className="model-compare-heading">
                <div>
                  <p className="eyebrow">Model landscape</p>
                  <h2 id="model-landscape-title">CORA orchestrates models; it does not replace them.</h2>
                  <p>Single-model endpoints generate an answer. CORA decides which configured endpoint should act, verifies the result, and changes course when the evidence fails.</p>
                </div>
                <span className="comparison-scope"><Info size={15} /> Architecture comparison · not a performance claim</span>
              </div>
              <div className="model-comparison-summary" aria-label="CORA model comparison summary">
                <span><Server size={18} /><strong>Models generate</strong><small>Reasoning, language, code, and multimodal output</small></span>
                <span><ShieldCheck size={18} /><strong>CORA verifies</strong><small>Deterministic and task-specific quality gates</small></span>
                <span><GitBranch size={18} /><strong>CORA adapts</strong><small>Bounded escalation with complete attempt accounting</small></span>
              </div>
              <div className="model-comparison-table" role="table" aria-label="CORA and representative model families">
                <div className="model-comparison-row model-comparison-head" role="row">
                  <span role="columnheader">Family / endpoint</span>
                  <span role="columnheader">Status</span>
                  <span role="columnheader">Best-fit role</span>
                  <span role="columnheader">Quality control</span>
                  <span role="columnheader">CORA relationship</span>
                </div>
                {modelComparisons.map((item) => (
                  <div className={`model-comparison-row ${item.featured ? 'featured' : ''}`} role="row" key={item.family}>
                    <span role="cell" data-label="Family / endpoint"><strong>{item.family}</strong><small>{item.examples}</small></span>
                    <span role="cell" data-label="Status"><b>{item.availability}</b></span>
                    <span role="cell" data-label="Best-fit role">{item.bestFit}</span>
                    <span role="cell" data-label="Quality control">{item.qualityControl}</span>
                    <span role="cell" data-label="CORA relationship">{item.coraRole}</span>
                  </div>
                ))}
              </div>
              <p className="model-comparison-disclaimer">Names such as GPT-5.6, GPT-6, Claude Opus, and Gemini are illustrative deployment references. Their availability, pricing, quality, latency, and CORA savings are not asserted or measured by this mock demo.</p>
            </section>
            {panelStudy && <section className={`panel-study ${panelStudy.panel_quality_adjusted_savings.value < 0 ? 'negative-evidence' : ''}`} id="proxy-panel" aria-label="Simulated blinded proxy panel">
              <div className="panel-study-heading">
                <div><p className="eyebrow">Blinded quality panel</p><h2>LLM proxies challenge the built-in evaluator.</h2></div>
                <span>{panelStudy.annotator_count} LLM proxies · {panelStudy.human_annotators} humans · {panelStudy.live_provider_calls} live calls</span>
              </div>
              <div className="panel-study-metrics">
                <div><span>Fleiss' kappa</span><strong>{panelStudy.agreement.fleiss_kappa_binary_pass.toFixed(3)}</strong></div>
                <div><span>Pairwise agreement</span><strong>{percent(panelStudy.agreement.pairwise_binary_agreement * 100)}</strong></div>
                <div><span>Panel-adjusted savings</span><strong>{percent(panelStudy.panel_quality_adjusted_savings.value * 100)}</strong></div>
                <div><span>Invoice delta</span><strong>{money(Math.max(...panelStudy.invoice_reconciliation.rows.map(row => Math.abs(row.difference_usd))))}</strong></div>
              </div>
              <div className="panel-strategies">
                {panelStudy.strategy_summary.map(item => <article key={item.strategy}><strong>{item.strategy === 'cora' ? 'CORA' : 'Large only'}</strong><span>{item.strict_majority_passes}/16 majority passes</span><span>{percent(item.mean_proxy_quality * 100)} mean proxy quality</span><span>{money(item.simulated_cost_per_majority_pass_usd)} / majority pass</span></article>)}
              </div>
              <p className="panel-disclaimer">Simulated LLM proxy panel, not human review. The generated invoice reconciles to the same mock telemetry, so it is not independent or authoritative billing evidence.</p>
            </section>}
            {benchmarkMetrics && <div className="credibility-metrics">
              <Metric icon={CircleDollarSign} label="Simulated quality-adjusted savings" value={percent(benchmarkMetrics.primary_metric.value * 100)} detail={`${percent(benchmarkMetrics.primary_metric.raw_cost_savings * 100)} raw × ${percent(benchmarkMetrics.primary_metric.quality_retention * 100)} simulated quality retention`} tone={benchmarkMetrics.primary_metric.value < 0 ? 'coral' : 'green'} />
              <Metric icon={ShieldCheck} label="Simulated quality retention" value={percent(benchmarkMetrics.primary_metric.quality_retention * 100)} detail={`Scenario success interval ${percent(benchmarkMetrics.success_rate_ci.lower * 100)}–${percent(benchmarkMetrics.success_rate_ci.upper * 100)}`} tone="blue" />
              <Metric icon={Timer} label="Added routing latency" value={`${benchmarkMetrics.added_routing_latency_ms.toFixed(0)} ms`} detail={`${percent(benchmarkMetrics.first_attempt_success_rate * 100)} first-attempt success`} tone="amber" />
              <Metric icon={GitBranch} label="Escalation overhead" value={money(benchmarkMetrics.escalation_overhead.estimated_cost_usd)} detail={`${percent(benchmarkMetrics.escalation_overhead.rate * 100)} of requests escalated`} tone="coral" />
            </div>}
            <div className="benchmark-table" id="strategy-results">
              <div className="benchmark-row benchmark-head"><span>Strategy</span><span>Success</span><span>Quality</span><span>Cost</span><span>Tokens</span><span>Latency</span></div>
              {benchmark.map((row) => <div className={`benchmark-row ${row.strategy === 'cora' ? 'highlight' : ''}`} key={row.strategy}><strong>{row.label || row.strategy.replace('_', ' ')}</strong><span>{percent(row.success_rate * 100)}</span><span>{percent(row.average_quality * 100)}</span><span>{money(row.total_estimated_cost_usd ?? row.estimated_cost_usd)}</span><span>{row.total_tokens}</span><span>{row.average_latency_ms} ms</span></div>)}
            </div>
            {benchmarkMetrics && <div className="fairness-grid" id="loss-evidence">
              <div><SectionTitle kicker="Cost waterfall" title="Every cost is included." /><dl className="policy-list"><div><dt>Generation</dt><dd>{money(benchmarkMetrics.cost_breakdown.inference_estimated_cost_usd)}</dd></div><div><dt>Verification</dt><dd>{money(benchmarkMetrics.cost_breakdown.verification_estimated_cost_usd)}</dd></div><div><dt>Failed attempts</dt><dd>{money(benchmarkMetrics.cost_breakdown.escalation_estimated_cost_usd)}</dd></div><div><dt>Cost / verified success</dt><dd>{money(benchmarkMetrics.cost_per_verified_success_usd)}</dd></div></dl></div>
              <div><SectionTitle kicker="Where CORA loses" title={`${benchmarkMetrics.loss_cases.length} disclosed loss cases.`} /><div className="loss-list">{benchmarkMetrics.loss_cases.length === 0 ? <p>No loss cases in this run.</p> : benchmarkMetrics.loss_cases.map((item) => <article key={item.fixture_id}><div><strong>{item.fixture_id}</strong><span>{item.task_type.replace('_', ' ')} · {item.attempts.join(' → ')}</span></div><b>+{money(item.cost_delta_usd)}</b></article>)}</div></div>
              <div><SectionTitle kicker="Direct frontier" title="CORA does not always start small." /><p className="section-copy">High-risk and capability-constrained requests correctly route directly to the frontier tier.</p><div className="direct-list">{benchmarkMetrics.direct_large_cases.map((item) => <span key={item}>{item}</span>)}</div></div>
            </div>}
            {fullCoraOptimization?.cost_breakdown && <section className="decomposition-panel" aria-labelledby="decomposition-title">
              <div><p className="eyebrow">Contribution decomposition</p><h2 id="decomposition-title">Where full CORA cost accumulates.</h2><p>Component amounts are costs, not savings. Cost-increasing verification, fallback, and recovery remain explicitly positive.</p></div>
              <dl>
                <div><dt>Successful provider attempts</dt><dd>{money(fullCoraOptimization.cost_breakdown.successful_provider_attempts_usd)}</dd></div>
                <div><dt>Failed retry / escalation</dt><dd className="cost-increase">+{money(fullCoraOptimization.cost_breakdown.failed_retry_escalation_usd)}</dd></div>
                <div><dt>Context optimization</dt><dd className="cost-increase">+{money(fullCoraOptimization.cost_breakdown.context_optimization_usd)}</dd></div>
                <div><dt>Verification</dt><dd className="cost-increase">+{money(fullCoraOptimization.cost_breakdown.verification_usd)}</dd></div>
                <div><dt>Recovery</dt><dd className="cost-increase">+{money(fullCoraOptimization.cost_breakdown.recovery_usd)}</dd></div>
                <div><dt>Total</dt><dd>{money(fullCoraOptimization.cost_breakdown.total_usd)}</dd></div>
              </dl>
              <div className="quality-guard-summary"><ShieldCheck size={18} /><span><strong>Quality guard: {fullCoraOptimization.quality_guard?.status ?? 'unavailable'}</strong><small>{fullCoraOptimization.quality_guard ? `${fullCoraOptimization.quality_guard.fallback_count} fallbacks · ${money(fullCoraOptimization.quality_guard.guard_overhead_cost_usd)} guard overhead · ${metricSourceLabel(fullCoraOptimization.quality_guard.metric_provenance)}` : 'No quality-guard evidence returned.'}</small></span></div>
            </section>}
            <div className="benchmark-details" id="case-results">
              <SectionTitle kicker="Evaluation detail" title={`${benchmarkItems.filter((item) => (benchmarkTask === 'all' || item.task_type === benchmarkTask) && (benchmarkStrategy === 'all' || item.strategy === benchmarkStrategy) && (benchmarkOutcome === 'all' || (benchmarkOutcome === 'pass' ? item.passed : !item.passed)) && (benchmarkEscalation === 'all' || (benchmarkEscalation === 'escalated' ? item.attempts.length > 1 : item.attempts.length <= 1))).length} matching strategy-fixture results.`} />
              <div className="benchmark-filters" aria-label="Benchmark case filters">
                <label>Task<select value={benchmarkTask} onChange={(event) => setBenchmarkTask(event.target.value)}><option value="all">All tasks</option>{Array.from(new Set(benchmarkItems.map((item) => item.task_type))).sort().map((value) => <option value={value} key={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
                <label>Strategy<select value={benchmarkStrategy} onChange={(event) => setBenchmarkStrategy(event.target.value)}><option value="all">All strategies</option>{Array.from(new Set(benchmarkItems.map((item) => item.strategy))).sort().map((value) => <option value={value} key={value}>{value.replaceAll('_', ' ')}</option>)}</select></label>
                <label>Outcome<select value={benchmarkOutcome} onChange={(event) => setBenchmarkOutcome(event.target.value)}><option value="all">Pass and fail</option><option value="pass">Pass</option><option value="fail">Fail</option></select></label>
                <label>Escalation<select value={benchmarkEscalation} onChange={(event) => setBenchmarkEscalation(event.target.value)}><option value="all">Any path</option><option value="direct">Single attempt</option><option value="escalated">Multiple attempts</option></select></label>
                <label>Evidence<select disabled><option>{benchmarkMeta.evidenceType.replaceAll('_', ' ')}</option></select></label>
                <label title="The current benchmark item contract does not expose per-case compression decisions.">Compression<select disabled aria-describedby="compression-filter-note"><option>Unavailable</option></select></label>
              </div>
              <p id="compression-filter-note" className="filter-note">Compression changed/refused is not available per fixture in the current evidence contract. Evidence: {benchmarkMeta.evidenceType.replaceAll('_', ' ')}.</p>
              <div className="benchmark-item-list">
                {benchmarkItems.filter((item) => (benchmarkTask === 'all' || item.task_type === benchmarkTask) && (benchmarkStrategy === 'all' || item.strategy === benchmarkStrategy) && (benchmarkOutcome === 'all' || (benchmarkOutcome === 'pass' ? item.passed : !item.passed)) && (benchmarkEscalation === 'all' || (benchmarkEscalation === 'escalated' ? item.attempts.length > 1 : item.attempts.length <= 1))).map((item) => <article key={`${item.strategy}-${item.fixture_id}`}><div><strong>{item.fixture_id}</strong><span>{item.strategy.replaceAll('_', ' ')} · {item.task_type.replaceAll('_', ' ')} · {item.risk_level} risk · {item.split}</span></div><div><b className={item.passed ? 'status-pass' : 'status-fail'}>{item.passed ? 'PASS · accepted' : 'FAIL · rejected'}</b><span>{item.passed ? 'Verification passed' : 'Quality gate not met'} · {item.attempts.join(' → ') || 'No attempt'}</span></div><div><span>{percent(item.quality_score * 100)} quality</span><span>{item.tokens} tokens · {money(item.estimated_cost_usd)}</span></div></article>)}
              </div>
            </div>
          </section>
        )}

        {tab === 'models' && (
          <section className="content-band page-section integrations-page">
            <div className="page-heading">
              <div><p className="eyebrow">Implemented interfaces</p><h1>Bring CORA to the workflow you already use.</h1><p className="section-copy">Every interface below is present in this repository. Runtime state and model health stay distinct from implementation availability.</p></div>
            </div>
            <div className="integration-state-grid" aria-label="Implemented integration states">
              <article><Globe2 size={20} /><span className="integration-state available"><Check size={13} /> Available</span><h2>OpenAI-compatible API</h2><p>Chat Completions, Responses, model listing, streaming, and CORA decision evidence.</p><code>/v1/chat/completions</code></article>
              <article><Cpu size={20} /><span className="integration-state available"><Check size={13} /> Available</span><h2>Python SDK</h2><p>Typed sync and async clients with cancellation, streaming, and typed retry guidance.</p><code>cora_sdk.CoraClient</code></article>
              <article><Layers3 size={20} /><span className="integration-state available"><Check size={13} /> Available</span><h2>TypeScript SDK</h2><p>Dependency-free Fetch client for Node and browsers with AbortSignal support.</p><code>@cora-ai/sdk</code></article>
              <article><Bot size={20} /><span className="integration-state configured"><ShieldCheck size={13} /> Configured</span><h2>MCP server</h2><p>Workspace stdio bridge with API-key or bearer-token environment authentication.</p><code>python -m app.mcp_server</code></article>
            </div>
            <div className="sdk-example-grid">
              {(Object.keys(integrationSnippets) as (keyof typeof integrationSnippets)[]).map((name) => <article key={name}>
                <header><div><span>{name} SDK</span><h2>Run a verified request</h2></div><button type="button" aria-label={`Copy ${name} SDK example`} onClick={() => void copyIntegrationSnippet(name)}>{copiedSnippet === name ? <Check size={16} /> : <Copy size={16} />} {copiedSnippet === name ? 'Copied' : 'Copy'}</button></header>
                <pre><code>{integrationSnippets[name]}</code></pre>
              </article>)}
            </div>
            <div className="registry-heading"><SectionTitle kicker="Provider-neutral registry" title="Configured capability tiers" /><p>Provider and tier health below comes from the active CORA registry.</p></div>
            <div className="model-grid">
              {models.map((model) => <article className="model-card" key={model.model_id}><div className="model-top"><span className={`tier-dot ${model.tier}`} /><div><p>{model.provider} · {model.tier} tier</p><h2>{model.model_id}</h2></div><span className={`health-label ${model.healthy ? '' : 'unavailable'}`}><i /> {model.healthy ? 'Healthy' : 'Unavailable'}</span></div><dl><div><dt>Context</dt><dd>{model.context_window.toLocaleString()}</dd></div><div><dt>Input / 1M</dt><dd>{money(model.input_price_per_million)}</dd></div><div><dt>Output / 1M</dt><dd>{money(model.output_price_per_million)}</dd></div><div><dt>Avg latency</dt><dd>{model.average_latency_ms} ms</dd></div></dl></article>)}
            </div>
          </section>
        )}

        {tab === 'governance' && (
          <section className="governance-page">
            <div className="page-heading">
              <div><p className="eyebrow">Enterprise control plane</p><h1>Govern every model decision.</h1></div>
              <span className="governance-state"><ShieldCheck size={17} /> {governance?.project.active ? 'Project active' : 'Local governance'}</span>
            </div>
            <section className="metric-grid governance-metrics">
              <Metric icon={Gauge} label="Monthly requests remaining" value={(governance?.quota.remaining.requests ?? 0).toLocaleString()} detail={`${governance?.quota.used.requests ?? 0} used this period`} tone="green" />
              <Metric icon={Zap} label="Tokens metered" value={(governance?.billing.tokens ?? 0).toLocaleString()} detail={`${(governance?.quota.remaining.tokens ?? 0).toLocaleString()} remaining`} tone="amber" />
              <Metric icon={CircleDollarSign} label="Estimated provider spend" value={money(governance?.billing.estimated_cost_usd ?? 0)} detail={`${money(governance?.billing.estimated_savings_usd ?? 0)} estimated saving`} tone="blue" />
              <Metric icon={GitBranch} label="Policy version" value={`v${governance?.policy.version ?? 1}`} detail={`Minimum quality ${percent((governance?.policy.min_quality ?? 0.8) * 100)}`} tone="coral" />
            </section>
            <section className="content-band governance-grid">
              <div className="governance-panel">
                <SectionTitle kicker="Routing policy" title="Project constraints" />
                <dl className="policy-list">
                  <div><dt>Allowed tiers</dt><dd>{governance?.policy.allowed_tiers.join(', ') ?? 'small, medium, large'}</dd></div>
                  <div><dt>Allowed providers</dt><dd>{governance?.policy.allowed_providers.join(', ') || 'Any registered provider'}</dd></div>
                  <div><dt>Maximum task cost</dt><dd>{money(governance?.policy.max_cost_usd ?? 1)}</dd></div>
                  <div><dt>Maximum latency</dt><dd>{(governance?.policy.max_latency_ms ?? 30000).toLocaleString()} ms</dd></div>
                </dl>
              </div>
              <div className="governance-panel">
                <SectionTitle kicker="Integration" title="Drop-in OpenAI compatibility" />
                <p className="section-copy">Point an OpenAI-style client at CORA and keep the standard request shape. Routing evidence is returned in the <code>cora</code> extension.</p>
                <div className="endpoint-block"><span>POST</span><code>/v1/chat/completions</code></div>
                <div className="endpoint-block"><span>POST</span><code>/v1/responses</code></div>
              </div>
            </section>
            <section className="content-band governance-grid">
              <div className="governance-panel">
                <SectionTitle kicker="Privacy and billing" title="Explicit operating posture" />
                <div className="control-notes">
                  <span><ShieldCheck size={16} /> API keys are stored only as hashes</span>
                  <span><Database size={16} /> Content retention is configurable per tenant</span>
                  <span><CircleDollarSign size={16} /> Billing values are estimates, not provider invoices</span>
                  <span><GitBranch size={16} /> Shadow results never replace primary responses</span>
                  <span><ShieldCheck size={16} /> Known quality misses are rejected before provider execution</span>
                </div>
              </div>
              <div className="governance-panel">
                <SectionTitle kicker="Audit trail" title="Recent governance events" />
                <div className="audit-list">
                  {(governance?.audit ?? []).length === 0 ? <p>No audit events yet.</p> : governance?.audit.map((event) => <article key={event.id}><div><strong>{event.event_type.replace('.', ' ')}</strong><span>{event.actor}</span></div><b className={event.status === 'success' ? 'status-pass' : 'status-fail'}>{event.status}</b></article>)}
                </div>
              </div>
            </section>
            <section className="content-band experiment-section" aria-labelledby="experiments-title">
              <div className="experiment-heading">
                <div id="experiments-title"><SectionTitle kicker="Routing experiments" title="Durable holdouts and rollback" /></div>
                <div className="experiment-create">
                  <label htmlFor="experiment-name">Experiment name</label>
                  <input id="experiment-name" value={experimentName} maxLength={120} onChange={(event) => setExperimentName(event.target.value)} />
                  <button className="primary" disabled={experimentBusy || !experimentName.trim()} onClick={() => void addExperiment()}><FlaskConical size={16} /> Create</button>
                </div>
              </div>
              <div className="experiment-list">
                {experiments.length === 0 ? <div className="view-state compact"><FlaskConical size={24} /><h2>No routing experiments</h2><p>Observed arm evidence will appear here.</p></div> : experiments.map((experiment) => (
                  <article className="experiment-card" key={experiment.id}>
                    <header><div><span>{experiment.status.replace('_', ' ')}</span><h2>{experiment.name}</h2></div><strong>{experiment.assignment_count} assignments</strong></header>
                    <div className="experiment-arms">{experiment.arms.map((arm) => { const observed = experiment.arms_summary[arm.name]; return <div key={arm.name}><span>{arm.control ? 'Control' : 'Treatment'}</span><strong>{arm.name}</strong><small>{observed?.completed ?? 0} completed · {percent((observed?.average_quality_score ?? 0) * 100)} quality · {money(observed?.average_estimated_cost_usd ?? 0)}</small></div> })}</div>
                    <footer><span>{experiment.decision_reason ?? 'No transition reason recorded'}</span><div>{experiment.status === 'DRAFT' && <button disabled={experimentBusy} onClick={() => void changeExperiment(experiment.id, 'start')}><Play size={14} /> Start</button>}{experiment.status === 'RUNNING' && <button disabled={experimentBusy} onClick={() => void changeExperiment(experiment.id, 'stop')}><Check size={14} /> Stop</button>}{(experiment.status === 'RUNNING' || experiment.status === 'STOPPED') && <button disabled={experimentBusy} onClick={() => void changeExperiment(experiment.id, 'rollback')}><RotateCcw size={14} /> Roll back</button>}</div></footer>
                  </article>
                ))}
              </div>
            </section>
          </section>
        )}

        {tab === 'diagnostics' && (
          <section className="diagnostics-page">
            <div className="page-heading">
              <div><p className="eyebrow">Runtime truth, not catalog promises</p><h1>Providers, plugins, and trust controls.</h1></div>
              <span className={`integrity-state ${auditIntegrity?.valid ? 'valid' : 'invalid'}`}><ShieldCheck size={17} /> {auditIntegrity?.valid ? 'Audit chain valid' : 'Audit status unavailable'}</span>
            </div>

            <section className="trust-strip" aria-label="CORA trust posture">
              <article><span>Audit chain</span><strong>{auditIntegrity?.verified_events ?? 0} verified events</strong><small>Sequence {auditIntegrity?.latest_sequence ?? 0} · digest {auditIntegrity?.latest_digest?.slice(0, 12) ?? 'genesis'}</small></article>
              <article><span>Deterministic gates</span><strong>{health?.evaluator_version ?? 'Not reported'}</strong><small>Verification is mandatory before a completed response.</small></article>
              <article><span>Privacy & retention</span><strong>{health?.reference_store.mode.replaceAll('_', ' ') ?? 'Not reported'}</strong><small>{health?.reference_store.encrypted_at_rest ? 'Encrypted at rest' : 'Encryption not reported'} · TTL {health?.reference_store.default_ttl_seconds ?? 0}s</small></article>
              <article><span>Routing policy</span><strong>{health?.routing_policy_version ?? 'Not reported'}</strong><small>Provider-neutral contract · complete attempt accounting</small></article>
            </section>

            <section className="release-evidence" aria-labelledby="release-evidence-title">
              <header><div><p className="eyebrow">Validated operating boundary</p><h2 id="release-evidence-title">Local production posture passes. Customer launch remains gated.</h2></div><span>Evidence · 2026-09-19</span></header>
              <div>{localReleaseEvidence.map((item) => <article key={item.label}><small>{item.label}</small><strong>{item.value}</strong><p>{item.detail}</p></article>)}</div>
              <p>Live-provider economics, independent quality review, sustained load, image security scanning, and deployment-owner approval remain external release gates.</p>
            </section>

            <section className="content-band">
              <SectionTitle kicker="Runtime diagnostics" title={`${plugins.length} registered implementations.`} />
              <div className="plugin-grid" aria-label="Plugin and provider diagnostics">
                {plugins.map((plugin) => {
                  const state = plugin.implementation === 'mocked' ? 'Mocked' : !plugin.installed ? 'Not installed' : !plugin.available ? 'Unavailable' : !plugin.enabled ? 'Disabled' : plugin.status
                  return <article className="plugin-card" key={plugin.plugin_id}>
                    <header><div><span>{plugin.kind.replaceAll('_', ' ')}</span><h2>{plugin.plugin_id}</h2></div><b className={`plugin-state ${plugin.health ? 'ready' : 'limited'}`}>{state}</b></header>
                    <dl><div><dt>Implementation</dt><dd>{plugin.implementation}</dd></div><div><dt>Version</dt><dd>{plugin.version}</dd></div><div><dt>Installed</dt><dd>{plugin.installed ? 'Yes' : 'No'}</dd></div><div><dt>Enabled</dt><dd>{plugin.enabled ? 'Yes' : 'No'}</dd></div><div><dt>Data egress</dt><dd>{plugin.data_egress ? 'External' : 'Local only'}</dd></div><div><dt>Health</dt><dd>{plugin.health ? 'Ready' : 'Limited'}</dd></div></dl>
                    <div className="capability-list">{plugin.capabilities.map(capability => <span key={capability}>{capability.replaceAll('_', ' ')}</span>)}</div>
                    {(plugin.fallback_reason || plugin.last_error) && <p><strong>Fallback:</strong> {plugin.fallback_reason ?? plugin.last_error}</p>}
                  </article>
                })}
              </div>
            </section>

            <section className="content-band limitations-panel" aria-label="Trust limitations">
              <div><SectionTitle kicker="Known limits" title="Claims stop where evidence stops." /><p>Mock-mode token, cost, latency, and quality values are simulated demo data. VS Code Copilot host-model usage is excluded from CORA provider savings.</p></div>
              <ul>{(supersetEvidence?.limitations ?? []).map(limitation => <li key={limitation}>{limitation}</li>)}</ul>
              {auditIntegrity && !auditIntegrity.valid && <ul>{auditIntegrity.errors.map(item => <li key={item}>{item}</li>)}</ul>}
              {auditIntegrity && <code>scope {auditIntegrity.scope_key} · legacy unverified {auditIntegrity.legacy_unverified_events}</code>}
            </section>
          </section>
        )}

        {tab === 'about' && (
          <section className="about-page">
            <div className="about-intro">
              <div>
                <p className="eyebrow">About CORA</p>
                <h1>Quality-aware AI infrastructure that pays attention to the bill.</h1>
              </div>
              <div className="about-intro-copy">
                <p>CORA is an inference control plane that gives every AI request the least expensive execution path known to satisfy its policy.</p>
                <p>It filters deterministic quality misses before spending tokens, verifies the selected result, and escalates only when runtime evidence reveals a new failure.</p>
                <div className="about-owner" aria-label="CORA creator">
                  <span>Built by</span>
                  <strong>Sandeep Suri</strong>
                  <a href="mailto:sandeepsuri@microsoft.com"><Mail size={15} /> sandeepsuri@microsoft.com</a>
                </div>
                <button className="primary" onClick={() => setTab('playground')}><Play size={17} /> See CORA route a request</button>
              </div>
            </div>

            <div className="about-value-grid">
              <article><CircleDollarSign size={22} /><h2>Prevent avoidable spend</h2><p>Skip models already known to miss the quality floor, while accounting for every necessary failed and escalated attempt.</p></article>
              <article><ShieldCheck size={22} /><h2>Protect quality</h2><p>Use deterministic gates and task-specific evaluators instead of trusting model confidence alone.</p></article>
              <article><Activity size={22} /><h2>Explain every decision</h2><p>Capture model eligibility, selection reasons, verification evidence, latency, tokens, and estimated cost.</p></article>
              <article><Globe2 size={22} /><h2>Stay provider-neutral</h2><p>Run in deterministic mock mode today and connect Azure or additional providers through replaceable adapters.</p></article>
            </div>

            <div className="about-section">
              <SectionTitle kicker="How it works" title="One request. A measured path to a verified answer." />
              <div className="flow-diagram" aria-label="CORA request lifecycle">
                <FlowStep number="01" title="Receive" detail="Prompt and constraints" />
                <ArrowRight className="flow-arrow" size={18} />
                <FlowStep number="02" title="Profile" detail="Task, risk, complexity" />
                <ArrowRight className="flow-arrow" size={18} />
                <FlowStep number="03" title="Filter" detail="Capability and limits" />
                <ArrowRight className="flow-arrow" size={18} />
                <FlowStep number="04" title="Route" detail="Lowest expected cost" />
                <ArrowRight className="flow-arrow" size={18} />
                <FlowStep number="05" title="Generate" detail="Selected provider" />
                <ArrowRight className="flow-arrow" size={18} />
                <FlowStep number="06" title="Verify" detail="Quality evidence" />
                <ArrowRight className="flow-arrow" size={18} />
                <FlowStep number="07" title="Escalate" detail="Only when needed" />
                <ArrowRight className="flow-arrow" size={18} />
                <FlowStep number="08" title="Complete" detail="Answer and telemetry" />
              </div>
              <div className="flow-outcomes">
                <span><Check size={15} /> Pass: return the verified answer</span>
                <span><GitBranch size={15} /> Fail: move to the next feasible model</span>
                <span><CircleDollarSign size={15} /> Stop: enforce cost, latency, and attempt limits</span>
              </div>
            </div>

            <div className="about-section architecture-section">
              <SectionTitle kicker="Architecture" title="A thin edge around one routing core." />
              <p className="section-copy">The website and VS Code agent use the same FastAPI control plane. Routing behavior stays in the orchestrator, while model providers and verifiers remain replaceable.</p>
              <div className="architecture-diagram" aria-label="CORA system architecture">
                <div className="architecture-column">
                  <p className="architecture-label">Experience</p>
                  <ArchitectureNode icon={Globe2} title="React dashboard" detail="Playground and analytics" />
                  <ArchitectureNode icon={Bot} title="VS Code agent" detail="MCP conversation surface" />
                </div>
                <ArrowRight className="architecture-arrow" size={22} />
                <div className="architecture-column">
                  <p className="architecture-label">Control plane</p>
                  <ArchitectureNode icon={Server} title="FastAPI" detail="Validated API boundary" emphasis />
                  <ArchitectureNode icon={GitBranch} title="CORA orchestrator" detail="Profile, route, verify, escalate" emphasis />
                </div>
                <ArrowRight className="architecture-arrow" size={22} />
                <div className="architecture-column architecture-services">
                  <p className="architecture-label">Decision services</p>
                  <ArchitectureNode icon={Cpu} title="Task profiler" detail="Complexity, risk, constraints" />
                  <ArchitectureNode icon={Layers3} title="Model registry + router" detail="Feasibility and expected cost" />
                  <ArchitectureNode icon={ShieldCheck} title="Verification engine" detail="Deterministic and rubric checks" />
                </div>
                <ArrowRight className="architecture-arrow" size={22} />
                <div className="architecture-column">
                  <p className="architecture-label">Execution and evidence</p>
                  <ArchitectureNode icon={Sparkles} title="Provider adapters" detail="Mock, Azure, future providers" />
                  <ArchitectureNode icon={Database} title="SQLite telemetry" detail="Runs, attempts, cost, quality" />
                </div>
              </div>
            </div>

            <div className="about-section use-cases-section">
              <div>
                <SectionTitle kicker="Where CORA helps" title="Built for repeated AI workloads." />
                <p className="section-copy">CORA is most valuable where request difficulty varies and organizations currently default every call to the same premium model.</p>
              </div>
              <div className="use-case-list">
                <span>Customer support classification</span>
                <span>Structured data extraction</span>
                <span>Summarization and rewriting</span>
                <span>Reasoning and synthesis</span>
                <span>Advertising quality review</span>
                <span>Policy-sensitive workflows</span>
              </div>
            </div>
          </section>
        )}
      </main>
    </div>
  )
}

function Metric({ icon: Icon, label, value, detail, tone, definition, evidence, period, loading = false, unavailable = false }: { icon: typeof Activity; label: string; value: string; detail: string; tone: string; definition?: string; evidence?: string; period?: string; loading?: boolean; unavailable?: boolean }) {
  const tooltipId = `metric-${label.toLowerCase().replaceAll(/[^a-z0-9]+/g, '-')}`
  return <article className={`metric ${tone} ${unavailable ? 'metric-unavailable' : ''}`} aria-busy={loading}>
    <div className="metric-topline"><div className="metric-icon"><Icon size={18} /></div>{definition && <span className="metric-tooltip"><button type="button" aria-label={`Definition and evidence for ${label}`} aria-describedby={tooltipId}><Info size={14} /></button><span id={tooltipId} role="tooltip"><strong>{definition}</strong>{evidence && <small>Evidence: {evidence}</small>}{period && <small>Time: {period}</small>}</span></span>}</div>
    {loading ? <div className="metric-skeleton" aria-hidden="true"><i /><i /><i /></div> : <><p>{label}</p><strong>{value}</strong><span>{detail}</span>{evidence && <small className="metric-evidence">{evidence} · {period}</small>}</>}
  </article>
}

function SectionTitle({ kicker, title }: { kicker: string; title: string }) {
  return <div className="section-title"><p className="eyebrow">{kicker}</p><h2>{title}</h2></div>
}

function FlowStep({ number, title, detail }: { number: string; title: string; detail: string }) {
  return <div className="flow-step"><span>{number}</span><strong>{title}</strong><p>{detail}</p></div>
}

function ArchitectureNode({ icon: Icon, title, detail, emphasis = false }: { icon: typeof Activity; title: string; detail: string; emphasis?: boolean }) {
  return <div className={`architecture-node ${emphasis ? 'emphasis' : ''}`}><Icon size={18} /><div><strong>{title}</strong><span>{detail}</span></div></div>
}

export default App
