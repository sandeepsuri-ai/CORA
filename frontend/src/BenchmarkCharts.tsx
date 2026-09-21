import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from 'recharts'

type StrategyDatum = {
  strategy: string
  estimated_cost_usd: number
  success_rate: number
}

type FrontierDatum = {
  name: string
  cost: number
  quality: number
  requests: number
}

export function StrategyComparisonChart({ data }: { data: StrategyDatum[] }) {
  return (
    <ResponsiveContainer width="100%" height={285}>
      <BarChart data={data} margin={{ top: 16, right: 8, left: -18, bottom: 4 }}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#21334f" />
        <XAxis dataKey="strategy" tickFormatter={(value: string) => value.replace('_', ' ')} tick={{ fontSize: 12 }} />
        <YAxis yAxisId="left" tick={{ fontSize: 12 }} />
        <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 12 }} />
        <Tooltip />
        <Legend />
        <Bar yAxisId="left" dataKey="success_rate" name="Success rate" fill="#39d39f" radius={[3, 3, 0, 0]} />
        <Bar yAxisId="right" dataKey="estimated_cost_usd" name="Estimated cost" fill="#fb7185" radius={[3, 3, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  )
}

export function CostQualityFrontier({ data }: { data: FrontierDatum[] }) {
  return (
    <ResponsiveContainer width="100%" height={300}>
      <ScatterChart margin={{ top: 22, right: 24, bottom: 28, left: 8 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#21334f" />
        <XAxis type="number" dataKey="cost" name="Estimated cost" unit="$" tick={{ fontSize: 11 }} label={{ value: 'Estimated total cost (USD)', position: 'insideBottom', offset: -18 }} />
        <YAxis type="number" dataKey="quality" name="Average quality" unit="%" domain={[0, 100]} tick={{ fontSize: 11 }} />
        <ZAxis type="number" dataKey="requests" range={[90, 240]} />
        <Tooltip cursor={{ strokeDasharray: '3 3' }} formatter={(value, name) => name === 'Average quality' ? `${Number(value).toFixed(1)}%` : `$${Number(value).toFixed(6)}`} />
        <Scatter name="Benchmark strategies" data={data} fill="#38bdf8" />
      </ScatterChart>
    </ResponsiveContainer>
  )
}
