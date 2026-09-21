import { expect, test } from '@playwright/test'

test('decision inspector exposes API-backed execution evidence', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-edge', 'The stateful escalation path is asserted once.')

  await page.goto('/app')
  await page.getByRole('tab', { name: 'Playground' }).click()
  await page.getByRole('button', { name: 'Hard: automatic escalation' }).click()
  await page.getByLabel('Prompt').fill(`Calculate the final answer for this complex reasoning problem A8-${Date.now()}`)
  await page.getByRole('button', { name: 'Run with CORA' }).click()

  await expect(page.getByRole('heading', { name: 'COMPLETED' })).toBeVisible()
  const inspector = page.getByRole('region', { name: 'Decision inspector' })
  await expect(inspector).toBeVisible()

  const selectedPlan = page.getByRole('region', { name: /Selected plan:/ })
  await expect(selectedPlan).toContainText('mock / mock-small')
  await expect(selectedPlan).toContainText('Expected total cost')
  await expect(selectedPlan).toContainText('Actual all-attempt cost')
  await expect(selectedPlan).toContainText('Verifier plan')
  await expect(selectedPlan).toContainText('Fallback sequence')

  const attempts = page.getByRole('region', { name: 'Attempts and verifier results' })
  await expect(attempts.getByText('mock-small', { exact: true })).toBeVisible()
  await expect(attempts.getByText('mock-medium', { exact: true })).toBeVisible()
  await expect(page.getByLabel('Verifier results for attempt 1')).toContainText('deterministic')
  await expect(page.getByLabel('Verifier results for attempt 2')).toContainText('mandatory')

  const recovery = page.getByRole('region', { name: 'Restore, retry, and escalation actions' })
  await expect(recovery).toContainText('next model tier')
  await expect(recovery).toContainText('after attempt 1')

  const cost = page.getByRole('region', { name: 'All-attempt cost decomposition' })
  await expect(cost).toContainText('failed retry escalation usd')
  await expect(cost).toContainText('total usd')

  const provenance = page.getByRole('region', { name: 'Metric provenance' })
  await expect(provenance).toContainText('Simulated demo data')
  await expect(provenance).toContainText('context tokens')

  const tokenUsage = page.getByRole('region', { name: 'Per-request token usage' })
  await expect(tokenUsage).toContainText('Premium-model baseline')
  await expect(tokenUsage).toContainText('CORA total')
  await expect(tokenUsage).toContainText(/Tokens saved|Additional tokens/)
  await expect(tokenUsage).toContainText('All attempts included')
  await expect(tokenUsage).toContainText('Simulated demo data')
})

test('context workbench shows the API compression decision and implementation', async ({ page }) => {
  await page.goto('/app')
  await page.getByRole('tab', { name: 'Context', exact: true }).click()
  await page.getByRole('button', { name: 'Optimize locally' }).click()

  const decision = page.getByLabel('Context optimization decision')
  await expect(decision).toBeVisible()
  await expect(decision).toContainText('Optimizer')
  await expect(decision).toContainText(/builtin-[a-z-]+ v\d/)
  await expect(decision).toContainText('Selected level')
  await expect(decision).toContainText('Information risk')
  await expect(decision).toContainText(/Eligible|Bypassed|Not eligible/)
  await expect(page.getByText(/Estimated|Measured locally/).last()).toBeVisible()
})

test('failed run keeps cost evidence but suppresses savings', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-edge', 'Failure accounting is asserted once.')

  await page.goto('/app')
  await page.getByRole('tab', { name: 'Playground' }).click()
  await page.getByRole('button', { name: 'Hard: automatic escalation' }).click()
  await page.getByLabel('Prompt').fill(`Calculate constrained failure A8-${Date.now()}`)
  await page.getByText('Advanced settings', { exact: true }).click()
  await page.getByLabel('Latency target (ms)').fill('200')
  await page.getByRole('button', { name: 'Run with CORA' }).click()

  await expect(page.getByRole('heading', { name: 'FAILED' })).toBeVisible()
  const cost = page.getByRole('region', { name: 'All-attempt cost decomposition' })
  await expect(cost).toContainText('No savings presentation for failed runs.')
  await expect(cost.getByText(/estimated cost saving/)).toHaveCount(0)
  await expect(page.getByRole('region', { name: 'Metric provenance' })).toContainText('Simulated demo data')
})

test('decision inspector remains within the mobile viewport', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile-edge', 'This assertion targets the mobile viewport.')

  await page.goto('/app')
  await page.getByRole('tab', { name: 'Playground' }).click()
  await page.getByLabel('Prompt').fill(`Classify this support ticket: Reset password A8-${Date.now()}`)
  await page.getByRole('button', { name: 'Run with CORA' }).click()
  await expect(page.getByRole('region', { name: 'Decision inspector' })).toBeVisible()

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)
  expect(overflow).toBe(false)
})

test('high-quality simple request avoids guaranteed retry tokens', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-edge', 'The deterministic routing assertion runs once.')

  await page.goto('/app')
  await page.getByRole('tab', { name: 'Playground' }).click()
  await page.getByLabel('Prompt').fill(`Whats up. ${Date.now()}`)
  await page.getByText('Advanced settings', { exact: true }).click()
  await page.locator('input[type="range"]').fill('0.9')
  await page.getByRole('button', { name: 'Run with CORA' }).click()

  await expect(page.getByRole('heading', { name: 'COMPLETED' })).toBeVisible()
  const attempts = page.getByRole('region', { name: 'Attempts and verifier results' })
  await expect(attempts.getByText('mock-large', { exact: true })).toBeVisible()
  await expect(attempts.getByText('mock-small', { exact: true })).toHaveCount(0)
  await expect(attempts.getByText('mock-medium', { exact: true })).toHaveCount(0)
  const tokenUsage = page.getByRole('region', { name: 'Per-request token usage' })
  await expect(tokenUsage).toContainText('CORA matched baseline token usage.')
  await expect(tokenUsage).toContainText('Same token volume as baseline')
})