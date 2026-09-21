import { expect, test } from '@playwright/test'

test('judge proof presents four evidence-backed scenarios in one click', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-edge', 'The deterministic proof is asserted once on desktop.')
  await page.goto('/demo')

  await expect(page.getByRole('heading', { name: 'One expensive model is not a quality strategy.' })).toBeVisible()
  await page.getByRole('tab', { name: /Trust/ }).click()
  await expect(page.getByLabel('Quality claim status')).toContainText('Eligible')
  await expect(page.getByLabel('Five quality guard fallbacks').locator('article')).toHaveCount(5)
  await page.getByRole('tab', { name: /Problem/ }).click()
  const runProof = page.getByRole('button', { name: 'Run proof', exact: true })

  const startedAt = Date.now()
  await runProof.click()
  await expect(page.getByText(/Proof 1 complete/)).toBeVisible({ timeout: 30_000 })
  expect(Date.now() - startedAt).toBeLessThan(180_000)

  await expect(page.getByLabel('Trace-driven decision stages').locator(':scope > .reached')).toHaveCount(9)
  await page.getByRole('tab', { name: /Evidence/ }).click()
  await expect(page.getByLabel('Baseline versus CORA evidence')).toContainText('all attempts')
  await expect(page.getByLabel('Verification evidence')).toContainText('checks passed')
  await expect(page.getByLabel('All cost evidence and classification')).toContainText('Artifact evidence')
})