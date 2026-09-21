import type {
  AgentRunRequest,
  AnalyzeAndOptimizeResponse,
  BenchmarkResponse,
  ContextOptimizeRequest,
  DashboardData,
  Experiment,
  GovernanceData,
  HealthResponse,
  LiveBenchmarkReadiness,
  Model,
  RunResult,
  SimulatedPanelStudy,
  Summary,
} from './types'

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000/api/v1'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })

  if (!response.ok) {
    throw new Error(`API request failed (${response.status})`)
  }

  return response.json() as Promise<T>
}

export function getSummary(): Promise<Summary> {
  return request('/dashboard/summary')
}

export function runAgent(payload: AgentRunRequest): Promise<RunResult> {
  return request('/agent/run', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function analyzeAndOptimize(payload: ContextOptimizeRequest): Promise<AnalyzeAndOptimizeResponse> {
  return request('/optimize', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function getDashboardData(): Promise<DashboardData> {
  const [health, summary, benchmark, models, liveReadiness, panelStudy] = await Promise.all([
    request<HealthResponse>('/health'),
    getSummary(),
    request<BenchmarkResponse>('/benchmark/run', {
      method: 'POST',
      body: JSON.stringify({ dataset_id: 'cora-context-v1', split: 'evaluation' }),
    }),
    request<Model[]>('/models'),
    request<LiveBenchmarkReadiness>('/benchmark/live/readiness'),
    request<SimulatedPanelStudy>('/benchmark/simulated-panel'),
  ])

  return { health, summary, benchmark, models, liveReadiness, panelStudy }
}

export async function getGovernanceData(projectId = 'demo-project'): Promise<GovernanceData> {
  const encodedProjectId = encodeURIComponent(projectId)
  const [project, quota, policy, billing, audit] = await Promise.all([
    request<GovernanceData['project']>(`/projects/${encodedProjectId}`),
    request<GovernanceData['quota']>(`/projects/${encodedProjectId}/quota`),
    request<GovernanceData['policy']>(`/projects/${encodedProjectId}/policy`),
    request<GovernanceData['billing']>(`/billing/export?project_id=${encodedProjectId}`),
    request<GovernanceData['audit']>(`/audit-logs?project_id=${encodedProjectId}&limit=8`),
  ])

  return { project, quota, policy, billing, audit }
}

export function getExperiments(): Promise<Experiment[]> {
  return request('/experiments')
}

export function createExperiment(name: string): Promise<Experiment> {
  return request('/experiments', {
    method: 'POST',
    body: JSON.stringify({
      name,
      arms: [
        { name: 'control', route_strategy: 'large_only', weight: 1, control: true },
        { name: 'cora', route_strategy: 'cora', weight: 1, control: false },
      ],
    }),
  })
}

export function transitionExperiment(
  experimentId: string,
  action: 'start' | 'stop' | 'rollback',
): Promise<Experiment> {
  return request(`/experiments/${encodeURIComponent(experimentId)}/${action}`, {
    method: 'POST',
    body: JSON.stringify({ reason: `Dashboard ${action}` }),
  })
}