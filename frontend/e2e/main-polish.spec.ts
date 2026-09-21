import { expect, test } from '@playwright/test'

test('product overview exposes proof, executive evidence, and transparent ROI', async ({ page }) => {
  await page.goto('/app')

  await expect(page.getByRole('heading', { name: /CORA Lower AI cost\. Preserve verified quality\./ })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Return to CORA public site' })).toHaveAttribute('href', '/')
  await expect(page.getByRole('link', { name: 'Run 3-minute proof' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Explore benchmark' })).toBeVisible()
  await expect(page.getByLabel('Latest real CORA trace preview')).toBeVisible()
  await expect(page.getByLabel('Live proof artifact preview')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Do not pay for a result already known to fail.' })).toBeVisible()
  await expect(page.getByText('Large direct', { exact: true })).toBeVisible()
  await expect(page.getByText('Fail closed', { exact: true })).toBeVisible()
  const vscodeAgent = page.getByRole('region', { name: 'CORA in VS Code' })
  await expect(vscodeAgent).toContainText('Select CORA')
  await expect(vscodeAgent).toContainText('Agent configured through MCP')
  await expect(vscodeAgent).toContainText('host-model usage is outside CORA telemetry')

  const metrics = page.getByLabel('CORA performance summary')
  for (const label of ['Verified requests', 'Baseline cost', 'CORA cost', 'Verified savings', 'Success rate', 'Quality delta', 'Escalation', 'Token reduction']) {
    await expect(metrics.getByText(label, { exact: true })).toBeVisible()
    await expect(metrics.getByRole('button', { name: `Definition and evidence for ${label}` })).toBeVisible()
  }

  await page.getByLabel('Monthly AI spend (USD)').fill('12000')
  await page.getByLabel('Eligible traffic (%)').fill('50')
  await page.getByLabel('Token reduction (%)').fill('20')
  await page.getByLabel('Verification overhead (%)').fill('5')
  await expect(page.getByText('$900.000', { exact: true })).toBeVisible()
  await expect(page.getByText('Monthly simulated estimate')).toBeVisible()
})

test('benchmark exposes frontier, decomposition, losses, and available filters', async ({ page }) => {
  await page.goto('/app')
  await page.getByRole('tab', { name: 'Benchmark', exact: true }).click()

  const claimGate = page.getByLabel('Benchmark claim gate')
  await expect(claimGate).toContainText('Quality gate passed')
  await expect(claimGate).toContainText('Quality fallbacks')
  await expect(claimGate.getByText('5', { exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Inspect the tradeoff, not just the winner.' })).toBeVisible()
  await expect(page.getByRole('table', { name: 'Semantic alternative for the cost-quality frontier' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Where full CORA cost accumulates.' })).toBeVisible()
  await expect(page.getByText('Component amounts are costs, not savings.')).toBeVisible()
  await expect(page.getByLabel('Benchmark case filters')).toBeVisible()
  await expect(page.getByText(/Compression changed\/refused is not available per fixture/)).toBeVisible()

  await page.getByLabel('Outcome').selectOption('fail')
  await expect(page.locator('.benchmark-item-list')).toContainText('FAIL · rejected')
})

test('main application has no horizontal clipping at configured viewport', async ({ page }) => {
  await page.goto('/app')
  await expect(page.getByRole('heading', { name: /Lower AI cost/ })).toBeVisible()

  const overviewOverflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)
  expect(overviewOverflow).toBe(false)

  await page.getByRole('tab', { name: 'Benchmark', exact: true }).click()
  const benchmarkOverflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)
  expect(benchmarkOverflow).toBe(false)
})

test('website presents quality preflight and the validated release boundary end to end', async ({ page }) => {
  await page.goto('/app')

  await page.getByRole('tab', { name: 'Playground' }).click()
  await page.getByLabel('Prompt').fill(`Whats up website E2E ${Date.now()}`)
  await page.getByText('Advanced settings', { exact: true }).click()
  await page.locator('input[type="range"]').fill('0.9')
  await page.getByRole('button', { name: 'Run with CORA' }).click()
  const eligibility = page.getByRole('region', { name: 'Pre-execution model eligibility' })
  await expect(eligibility).toContainText('Known quality misses skipped')
  await expect(eligibility).toContainText('1 provider call')
  await expect(eligibility).toContainText('Skipped tiers consumed zero provider tokens')

  await page.getByRole('tab', { name: 'Benchmark', exact: true }).click()
  await expect(page.getByText('Interactive efficiency guard is active.')).toBeVisible()
  await expect(page.getByText(/Frozen fixture routes remain unchanged/)).toBeVisible()

  await page.getByRole('tab', { name: 'Governance' }).click()
  await expect(page.getByText('Known quality misses are rejected before provider execution')).toBeVisible()

  await page.getByRole('tab', { name: 'Trust & plugins' }).click()
  await expect(page.getByRole('heading', { name: 'Local production posture passes. Customer launch remains gated.' })).toBeVisible()
  await expect(page.getByText('402.98 ms p95')).toBeVisible()
  await expect(page.getByText(/Live-provider economics.*remain external release gates/)).toBeVisible()

  await page.getByRole('tab', { name: 'About CORA' }).click()
  await expect(page.getByText(/filters deterministic quality misses before spending tokens/)).toBeVisible()
})