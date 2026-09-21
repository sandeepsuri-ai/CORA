import { expect, test } from '@playwright/test'

test('overview loads live CORA analytics', async ({ page }) => {
  await page.goto('/app')

  await expect(page.getByRole('heading', { name: /CORA Lower AI cost\. Preserve verified quality\./ })).toBeVisible()
  await expect(page.getByLabel('CORA optimize route verify workflow')).toContainText('Optimize')
  await expect(page.getByLabel('CORA optimize route verify workflow')).toContainText('Route')
  await expect(page.getByLabel('CORA optimize route verify workflow')).toContainText('Verify')
  await expect(page.getByText('Verified requests', { exact: true })).toBeVisible()
  await expect(page.getByText('Baseline cost', { exact: true })).toBeVisible()
  await expect(page.getByText('CORA cost', { exact: true })).toBeVisible()
  await expect(page.getByText('Verified savings', { exact: true })).toBeVisible()
  await expect(page.getByText('Token reduction', { exact: true })).toBeVisible()
})

test('hard request shows verified automatic escalation', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-edge', 'Escalation is asserted once before caching.')
  await page.goto('/app')
  await page.getByRole('tab', { name: 'Playground' }).click()
  await page.getByRole('button', { name: 'Hard: automatic escalation' }).click()
  await page.locator('.composer textarea').first().fill(`Calculate the final answer for this complex reasoning problem ${Date.now()}`)
  await page.getByRole('button', { name: 'Run with CORA' }).click()

  await expect(page.getByRole('heading', { name: 'COMPLETED' })).toBeVisible()
  await expect(page.getByText('mock-small', { exact: true }).first()).toBeVisible()
  await expect(page.getByText('mock-medium', { exact: true }).first()).toBeVisible()
  await expect(page.getByText('ESCALATING', { exact: true }).first()).toBeVisible()
})

test('about view presents product flow and architecture', async ({ page }) => {
  await page.goto('/app')
  await page.getByRole('tab', { name: 'About CORA' }).click()

  await expect(page.getByText('Quality-aware AI infrastructure that pays attention to the bill.')).toBeVisible()
  await expect(page.getByLabel('CORA creator')).toContainText('Sandeep Suri')
  await expect(page.getByRole('link', { name: /sandeepsuri@microsoft\.com/ })).toHaveAttribute('href', 'mailto:sandeepsuri@microsoft.com')
  await expect(page.getByLabel('CORA request lifecycle')).toBeVisible()
  await expect(page.getByLabel('CORA system architecture')).toBeVisible()
})

test('governance view presents policy, metering, and OpenAI integration', async ({ page }) => {
  await page.goto('/app')
  await page.getByRole('tab', { name: 'Governance' }).click()

  await expect(page.getByText('Govern every model decision.')).toBeVisible()
  await expect(page.getByText('Project constraints')).toBeVisible()
  await expect(page.getByText('/v1/chat/completions')).toBeVisible()
  await expect(page.getByText('Estimated provider spend')).toBeVisible()
})

test('benchmark leads with methodology and discloses loss cases', async ({ page }) => {
  await page.goto('/app')
  await page.getByRole('tab', { name: 'Benchmark', exact: true }).click()

  await expect(page.getByText('Methodology before headline')).toBeVisible().catch(async () => {
    await expect(page.getByText('Deterministic scenario simulation')).toBeVisible()
  })
  await expect(page.getByText('Simulated quality-adjusted savings')).toBeVisible()
  await expect(page.getByText(/disclosed loss cases/)).toBeVisible()
  await expect(page.getByText('CORA does not always start small.')).toBeVisible()
  await expect(page.getByText('CORA orchestrates models; it does not replace them.')).toBeVisible()
  await expect(page.getByText('GPT-5.x / GPT-6-class endpoint')).toBeVisible()
  await expect(page.getByText('Claude Opus-class endpoint')).toBeVisible()
  await expect(page.getByText(/availability, pricing, quality, latency, and CORA savings are not asserted/)).toBeVisible()
  await expect(page.getByText('LLM proxies challenge the built-in evaluator.')).toBeVisible()
  await expect(page.getByText(/4 LLM proxies · 0 humans · 0 live calls/)).toBeVisible()
  await expect(page.getByText(/not independent or authoritative billing evidence/)).toBeVisible()
  await expect(page.getByText('Cost per verified success across four paired arms.')).toBeVisible()
  await expect(page.getByText('Full Cora', { exact: true })).toBeVisible()
})

test('optimized request shows plan and metric provenance', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-edge', 'Control-loop trace is asserted once.')
  await page.goto('/app')
  await page.getByRole('tab', { name: 'Playground' }).click()
  await page.getByLabel('Optional context').fill(`${'INFO service healthy\n'.repeat(80)}FATAL dependency unavailable`)
  await page.getByText('Optimize context locally').click()
  await page.getByRole('button', { name: 'Run with CORA' }).click()

  await expect(page.locator('.plan-summary').getByText('Execution plan', { exact: true })).toBeVisible()
  await expect(page.getByLabel('Metric provenance')).toContainText('simulated demo')
  await expect(page.getByText('CONTENT INSPECTED', { exact: true })).toBeVisible()
  await expect(page.getByText('EXECUTION PLANNED', { exact: true })).toBeVisible()
})

test('judge demo runs two actual routes and displays artifact evidence', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-edge', 'The stateful judge execution is asserted once.')
  await page.goto('/demo')

  await expect(page.getByRole('heading', { name: 'One expensive model is not a quality strategy.' })).toBeVisible()
  await page.getByRole('button', { name: 'Run proof', exact: true }).click()
  await expect(page.getByText(/Proof 1 complete/)).toBeVisible({ timeout: 30_000 })
  await page.getByRole('tab', { name: /Trust/ }).click()
  await expect(page.getByLabel('Quality claim status')).toContainText('Eligible')
  await expect(page.getByLabel('Five quality guard fallbacks').locator('article')).toHaveCount(5)
  await expect(page.getByRole('button', { name: 'Run proof again' })).toBeEnabled()
})

test('failed request is not presented as verified or savings', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-edge', 'Failure semantics are asserted once.')
  await page.goto('/app')
  await page.getByRole('tab', { name: 'Playground' }).click()
  await page.getByRole('button', { name: 'Hard: automatic escalation' }).click()
  await page.getByLabel('Prompt').fill(`Calculate constrained failure ${Date.now()}`)
  await page.getByText('Advanced settings', { exact: true }).click()
  await page.getByLabel('Latency target (ms)').fill('200')
  await page.getByRole('button', { name: 'Run with CORA' }).click()

  await expect(page.getByRole('heading', { name: 'FAILED' })).toBeVisible()
  await expect(page.getByText('No verified response')).toBeVisible()
  await expect(page.locator('.fail-pill')).toBeVisible()
  await expect(page.locator('.savings-line')).toHaveCount(0)
})

test('judge demo does not overflow on mobile', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile-edge', 'This assertion targets the mobile viewport.')
  await page.goto('/demo')

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)
  expect(overflow).toBe(false)
})

test('mobile dashboard does not overflow horizontally', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile-edge', 'This assertion targets the mobile viewport.')
  await page.goto('/app')

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)
  expect(overflow).toBe(false)
})