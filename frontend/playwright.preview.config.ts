import { defineConfig } from '@playwright/test'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { randomUUID } from 'node:crypto'

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/public-preview.preview.ts',
  outputDir: join(tmpdir(), `cora-preview-test-${randomUUID()}`),
  reporter: 'line',
  use: {
    channel: 'msedge',
    launchOptions: {
      ignoreDefaultArgs: ['--headless'],
      args: ['--headless=new'],
    },
    proxy: { server: 'http://127.0.0.1:1', bypass: '127.0.0.1' },
    serviceWorkers: 'block',
  },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1280, height: 800 } } },
    { name: 'mobile', use: { viewport: { width: 360, height: 800 } } },
  ],
})
