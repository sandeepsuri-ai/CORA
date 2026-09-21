import { defineConfig, devices } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const backendPython = process.platform === 'win32' ? '.\\.venv\\Scripts\\python.exe' : 'python'
const backendPort = Number(process.env.CORA_E2E_BACKEND_PORT ?? 18_000)
const frontendPort = Number(process.env.CORA_E2E_FRONTEND_PORT ?? 15_173)
const runId = randomUUID()
const databasePath = join(tmpdir(), `cora-e2e-${runId}.db`).replaceAll('\\', '/')

export default defineConfig({
  testDir: './e2e',
  outputDir: join(tmpdir(), `cora-playwright-${runId}`),
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: 'line',
  use: {
    baseURL: `http://127.0.0.1:${frontendPort}`,
    channel: 'msedge',
    trace: 'retain-on-failure',
  },
  projects: [
    { name: 'desktop-edge', testMatch: '**/*.spec.ts', use: { ...devices['Desktop Edge'], viewport: { width: 1280, height: 720 } } },
    { name: 'mobile-edge', testMatch: '**/viewport-polish.spec.ts', use: { viewport: { width: 390, height: 844 } } },
    { name: 'tablet-portrait', testMatch: '**/viewport-polish.spec.ts', use: { viewport: { width: 768, height: 1024 } } },
    { name: 'tablet-landscape', testMatch: '**/viewport-polish.spec.ts', use: { viewport: { width: 1024, height: 768 } } },
    { name: 'desktop-wide', testMatch: '**/viewport-polish.spec.ts', use: { viewport: { width: 1440, height: 900 } } },
  ],
  webServer: [
    {
      command: `${backendPython} -m uvicorn app.main:app --host 127.0.0.1 --port ${backendPort}`,
      cwd: '../backend',
      url: `http://127.0.0.1:${backendPort}/api/v1/health`,
      env: {
        ...process.env,
        CORA_DATABASE_URL: `sqlite:///${databasePath}`,
        CORA_CORS_ORIGINS: `http://127.0.0.1:${frontendPort}`,
      },
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${frontendPort}`,
      url: `http://127.0.0.1:${frontendPort}`,
      env: {
        ...process.env,
        VITE_API_URL: `http://127.0.0.1:${backendPort}/api/v1`,
      },
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
})