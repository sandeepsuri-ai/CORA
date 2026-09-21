export type JsonObject = Record<string, unknown>
export type TaskType =
  | 'auto'
  | 'classification'
  | 'extraction'
  | 'summarization'
  | 'rewriting'
  | 'complex_reasoning'
  | 'grammar_classification'
  | 'ad_quality'
  | 'policy_ad_review'

export interface RunConstraints {
  quality_threshold?: number
  max_cost_usd?: number
  max_latency_ms?: number
  max_attempts?: number
  output_format?: 'text' | 'json' | 'markdown'
  requires_tools?: boolean
  allowed_tiers?: string[]
  allowed_providers?: string[]
  required_terms?: string[]
  prohibited_terms?: string[]
  verbosity?: 'terse' | 'balanced' | 'detailed'
  reasoning_effort?: 'low' | 'medium' | 'high'
  temperature?: number | null
  max_output_tokens?: number | null
  max_critical_information_loss_risk?: number
  response_schema?: JsonObject | null
}

export interface AgentRunRequest {
  prompt: string
  context?: string | null
  task_type?: TaskType
  constraints?: RunConstraints
  expected_answer?: unknown
  route_strategy?: string
  mode?: 'mock' | 'azure' | 'multi'
  retention_mode?: 'metadata_only' | 'pii_redacted' | 'full'
  optimize_context?: boolean
  optimization_mode?: string
  exactness?: boolean
  required_evidence?: string[]
  context_segments?: JsonObject[]
}

export interface AgentRunResponse {
  run_id: string
  status: string
  answer?: unknown
  attempts?: JsonObject[]
  trace?: JsonObject[]
  total_input_tokens?: number
  total_output_tokens?: number
  estimated_cost_usd?: number
  latency_ms?: number
  quality_score?: number
  cache_hit?: boolean
  demo_data?: boolean
  vaeg_mode?: 'legacy' | 'shadow' | 'candidate' | 'active'
  context_optimization?: JsonObject | null
  execution_plan?: JsonObject | null
  metric_sources?: JsonObject
  [key: string]: unknown
}

export interface ContextOptimizeRequest {
  content: string
  prompt?: string
  task_type?: TaskType
  optimization_mode?: string
  exactness?: boolean
}

export interface ContextOptimizeResponse {
  compression_id?: string | null
  optimized_content: string
  content_type?: string
  method?: string
  estimated_tokens_saved?: number
  estimated_reduction_percent?: number
  changed?: boolean
  reversible?: boolean
  metric_source?: string
  retrieval_policy?: string
  optimizer_id?: string
  skip_reason?: string | null
  [key: string]: unknown
}

export interface ContextRestoreResponse {
  restored: Array<{ reference_id: string; content: string }>
  missing_reference_ids: string[]
}

export interface EvaluateRequest {
  task_type: TaskType
  candidate: unknown
  expected_answer?: unknown
  threshold?: number
  original_evidence?: string | null
  required_evidence?: string[]
  response_schema?: JsonObject | null
}

export interface ChatCompletionRequest {
  messages: JsonObject[]
  model?: string
  stream?: boolean
  max_tokens?: number
  temperature?: number
  response_format?: JsonObject
  tools?: JsonObject[]
  tool_choice?: string | JsonObject | null
  cora_quality_threshold?: number
  cora_max_cost_usd?: number
  cora_max_latency_ms?: number
  cora_shadow_mode?: boolean
  cora_optimize_context?: boolean
}

export interface RequestOptions {
  signal?: AbortSignal
  timeoutMs?: number
}