import { gzipSync } from 'node:zlib'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

const routeBudgets = {
  CommercialHome: { label: '/', rawBytes: 248_000, gzipBytes: 77_000 },
  App: { label: '/app', rawBytes: 680_000, gzipBytes: 200_000 },
  JudgeDemo: { label: '/demo', rawBytes: 235_000, gzipBytes: 75_000 },
} as const

function bundleBudgetPlugin(): Plugin {
  return {
    name: 'cora-bundle-budget',
    generateBundle(_options, bundle) {
      const chunks = Object.values(bundle).filter((output) => output.type === 'chunk')
      const chunksByFileName = new Map(chunks.map((chunk) => [chunk.fileName, chunk]))
      const entryChunk = chunks.find((chunk) => chunk.isEntry)

      if (!entryChunk) this.error('Bundle budget could not find the application entry chunk.')

      for (const [routeName, budget] of Object.entries(routeBudgets)) {
        const routeChunk = chunks.find((chunk) => chunk.name === routeName)
        if (!routeChunk) this.error(`Bundle budget could not find the ${routeName} route chunk.`)

        const routeFiles = new Set<string>()
        const addStaticDependencies = (fileName: string) => {
          if (routeFiles.has(fileName)) return
          routeFiles.add(fileName)
          const chunk = chunksByFileName.get(fileName)
          chunk?.imports.forEach(addStaticDependencies)
        }
        addStaticDependencies(entryChunk.fileName)
        addStaticDependencies(routeChunk.fileName)

        const routeChunks = [...routeFiles]
          .map((fileName) => chunksByFileName.get(fileName))
          .filter((chunk) => chunk !== undefined)
        const rawBytes = routeChunks.reduce((total, chunk) => total + Buffer.byteLength(chunk.code), 0)
        const gzipBytes = routeChunks.reduce((total, chunk) => total + gzipSync(chunk.code).byteLength, 0)
        const formatKilobytes = (bytes: number) => `${(bytes / 1_000).toFixed(2)} kB`

        console.log(
          `[bundle-budget] ${budget.label}: ${formatKilobytes(rawBytes)} raw / ${formatKilobytes(gzipBytes)} gzip`,
        )

        if (rawBytes > budget.rawBytes || gzipBytes > budget.gzipBytes) {
          this.error(
            `${budget.label} exceeds its ${formatKilobytes(budget.rawBytes)} raw / ${formatKilobytes(budget.gzipBytes)} gzip budget.`,
          )
        }

        if (routeName === 'JudgeDemo') {
          const includesCharts = routeChunks.some((chunk) =>
            Object.keys(chunk.modules).some((id) => id.includes('/node_modules/recharts/') || id.includes('/node_modules/d3-')),
          )
          if (includesCharts) this.error('/demo must not load the charting bundle.')
        }
      }
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), bundleBudgetPlugin()],
  server: {
    watch: {
      ignored: ['**/public/social-preview.png'],
    },
  },
})
