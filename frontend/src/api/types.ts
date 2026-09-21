export type RunStatus = 'COMPLETED' | 'FAILED' | 'REVIEW_REQUIRED'

export type MetricSource =
  | 'simulated_demo'
  | 'simulated_estimate'
  | 'measured_local'
  | 'provider_reported'
  | 'provider_reported_or_estimated'
  | 'estimated'
  | 'character_estimate'
  | 'verification'
  | string

export type GovernanceData = {
  project: { id: string; name: string; active: boolean }
  quota: {
    period: string
    limits: { requests: number; tokens: number; estimated_cost_usd: number }
    used: { requests: number; tokens: number; estimated_cost_usd: number }
    remaining: { requests: number; tokens: number; estimated_cost_usd: number }
    exceeded: boolean
  }
  policy: {
    version: number
    min_quality: number
    max_cost_usd: number
    max_latency_ms: number
    allowed_tiers: string[]
    allowed_providers: string[]
  }
  billing: {
    authoritative_billing: boolean
    requests: number
    tokens: number
    estimated_cost_usd: number
    baseline_estimated_cost_usd: number
    estimated_savings_usd: number
  }
  audit: { id: string; event_type: string; status: string; actor: string; created_at: string }[]
}

export type ExperimentArm = {
  name: string
  route_strategy: 'cora' | 'small_only' | 'medium_only' | 'large_only' | 'static'
  weight: number
  control: boolean
}

export type ExperimentArmSummary = {
  assignments: number
  completed: number
  successful: number
  average_estimated_cost_usd: number
  average_quality_score: number
  average_latency_ms: number
}

export type Experiment = {
  id: string
  project_id: string
  name: string
  status: 'DRAFT' | 'RUNNING' | 'STOPPED' | 'ROLLED_BACK'
  arms: ExperimentArm[]
  fallback_arm: string
  decision_reason: string | null
  assignment_count: number
  arms_summary: Record<string, ExperimentArmSummary>
  statistical_significance: null
  winner_arm: null
  created_at: string
  updated_at: string
}

export type RecentRun = {
  run_id: string
  created_at: string
  prompt_preview: string
  task_type: string
  status: RunStatus
  selected_model: string | null
  attempt_count: number
  quality_score: number
  estimated_cost_usd: number
  latency_ms: number
  cache_hit: boolean
}

export type Summary = {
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
  performance_by_task_type: Record<string, {
    requests: number
    success_rate: number
    average_quality: number
    estimated_cost_usd: number
    average_latency_ms: number
  }>
  recent_runs: RecentRun[]
}

export type Verification = {
  evaluator: string
  evaluator_version: string
  score: number
  threshold: number
  passed: boolean
  deterministic: boolean
  mandatory: boolean
  reason: string
}

export type Attempt = {
  attempt: number
  model_id: string
  tier: string
  answer: unknown
  estimated_cost_usd: number
  input_tokens: number
  output_tokens: number
  latency_ms: number
  passed: boolean
  verification: Verification[]
  error: string | null
  retry: number
  token_source: MetricSource
  cost_source: MetricSource
  context_variant: string
  finish_reason: string | null
  parent_attempt: number | null
}

export type ExecutionPlan = {
  plan_id: string
  context_variant: string
  compression_strategy: string
  compression_level: string
  model_id: string
  provider: string
  max_output_tokens: number
  reasoning_effort: string
  verification_strategy: string[]
  fallback_sequence: string[]
  expected_input_tokens: number
  expected_output_tokens: number
  expected_total_cost_usd: number
  expected_success_probability: number
  expected_cost_per_verified_success_usd: number
  estimated_information_risk: number
  critical_information_loss_risk_upper_bound: number
  evidence_confidence: number
  estimate_provenance: string
  estimated_restoration_tokens: number
  expected_restoration_cost_usd: number
  planned_attempts: Record<string, unknown>[]
  vaeg: Record<string, unknown> | null
  explanations: string[]
}

export type RecoveryAction = {
  action: string
  attribution: string
  confidence: string
  reason: string
  parent_attempt: number | null
  from_context_variant: string | null
  to_context_variant: string | null
  restored_span_ids: string[]
  restored_estimated_tokens: number
}

export type BaselineComparison = {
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
}

export type ContextOptimization = {
  compression_id: string | null
  optimized_content?: string
  content_type: string
  method: string
  original_chars: number
  optimized_chars: number
  original_estimated_tokens: number
  optimized_estimated_tokens: number
  estimated_tokens_saved: number
  estimated_reduction_percent: number
  changed: boolean
  reversible: boolean
  metric_source: MetricSource
  retrieval_policy: string
  cache_stable: boolean
  volatile_matches: number
  optimizer_id: string
  optimizer_version: string
  compression_level: string
  estimated_information_risk: number
  skip_reason: string | null
  duration_ms: number
}

export type RunResult = {
  run_id: string
  status: RunStatus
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
  cache_type: string | null
  cache_source_run_id: string | null
  demo_data: boolean
  vaeg_mode: 'legacy' | 'shadow' | 'candidate' | 'active'
  baseline_comparison: BaselineComparison | null
  context_optimization: ContextOptimization | null
  output_shaping: {
    verbosity: string
    reasoning_effort: string
    method: string
    measured_output_savings: boolean
    max_output_tokens: number | null
  } | null
  execution_plan: ExecutionPlan | null
  recovery_actions: RecoveryAction[]
  cost_breakdown: Record<string, number>
  metric_sources: Record<string, MetricSource>
}

export type AgentRunRequest = {
  prompt: string
  context: string | null
  optimize_context: boolean
  task_type: string
  expected_answer?: unknown
  constraints: {
    quality_threshold: number
    max_cost_usd: number
    max_latency_ms: number
    output_format: string
    max_output_tokens: number
    max_critical_information_loss_risk?: number
  }
}

export type ContextOptimizeRequest = {
  content: string
  prompt: string
  task_type: string
  optimization_mode: 'auto' | 'off' | 'conservative' | 'balanced' | 'aggressive'
  exactness?: boolean
}

export type AnalyzeAndOptimizeResponse = {
  inspection: {
    content_types: string[]
    original_tokens: number
    redundancy_score: number
    density_score: number
    exactness_required: boolean
    evidence_critical: boolean
    safety_signals: string[]
    metric_source: MetricSource
  }
  plan: {
    selected_level: string
    eligible: boolean
    estimated_information_risk: number
    reasons: string[]
    skip_reason: string | null
  }
  result: {
    compression_id: string | null
    optimized_content: string
    content_type: string
    method: string
    original_estimated_tokens: number
    optimized_estimated_tokens: number
    estimated_tokens_saved: number
    estimated_reduction_percent: number
    changed: boolean
    reversible: boolean
    retrieval_policy: string
    metric_source: MetricSource
    optimizer_id: string
    optimizer_version: string
    duration_ms: number
  }
}

export type OptimizationBenchmarkRow = {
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
    metric_provenance: MetricSource
  }
  metric_source: MetricSource
}

export type BenchmarkRow = {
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

export type BenchmarkMetrics = {
  primary_metric: { value: number; raw_cost_savings: number; quality_retention: number; formula: string }
  cost_per_verified_success_usd: number
  added_routing_latency_ms: number
  first_attempt_success_rate: number
  success_rate_ci: { lower: number; upper: number; confidence: number }
  cost_breakdown: {
    inference_estimated_cost_usd: number
    verification_estimated_cost_usd: number
    escalation_estimated_cost_usd: number
    total_estimated_cost_usd: number
  }
  escalation_overhead: { estimated_cost_usd: number; rate: number }
  loss_cases: { fixture_id: string; task_type: string; cost_delta_usd: number; attempts: string[] }[]
  direct_large_cases: string[]
  difficulty_distribution: Record<string, { requests: number; success_rate: number; average_quality: number; estimated_cost_usd: number }>
  performance_by_task: Record<string, { requests: number; success_rate: number; average_quality: number; estimated_cost_usd: number }>
  limitations: string[]
}

export type SimulatedPanelStudy = {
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

export type BenchmarkItem = {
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

export type BenchmarkResponse = {
  results: BenchmarkRow[]
  items: BenchmarkItem[]
  metrics: BenchmarkMetrics
  optimization_results?: OptimizationBenchmarkRow[]
  evidence_type: string
  dataset_split: string
  dataset_frozen_at: string
  methodology: string
  fixture_count: number
  total_fixture_count: number
}

export type Model = {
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

export type HealthResponse = {
  status: string
  mode: string
  demo_data: boolean
  provider_healthy: boolean
  database_healthy: boolean
  configured_models: number
  routing_policy_version: string
  evaluator_version: string
  optimizer_providers: { optimizer_id: string; version: string }[]
  reference_store: { mode: string; encrypted_at_rest: boolean; default_ttl_seconds: number }
  feature_flags: Record<string, boolean>
}

export type LiveBenchmarkReadiness = {
  configured: boolean
  enabled: boolean
  economical_deployment_configured: boolean
  frontier_deployment_configured: boolean
  credentials_present: boolean
  prices_configured: boolean
}

export type PluginReadiness = {
  plugin_id: string
  kind: string
  ready: boolean
  enabled: boolean
  available: boolean
  status: 'ready' | 'disabled' | 'degraded'
  reason: string | null
  optional_dependency: string | null
}

export type DashboardData = {
  health: HealthResponse
  summary: Summary
  benchmark: BenchmarkResponse
  models: Model[]
  liveReadiness: LiveBenchmarkReadiness
  panelStudy: SimulatedPanelStudy
}