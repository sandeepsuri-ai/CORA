import { expect, test } from '@playwright/test'


test('creates, starts, and rolls back a routing experiment', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-edge', 'Lifecycle is asserted once.')
  await page.goto('/app')
  await page.getByRole('tab', { name: 'Governance' }).click()

  const name = `Browser holdout ${Date.now()}`
  await page.getByLabel('Experiment name').fill(name)
  await page.getByRole('button', { name: 'Create' }).click()
  const experiment = page.locator('.experiment-card').filter({ hasText: name })
  await expect(experiment).toContainText('DRAFT')
  await expect(experiment).toContainText('0 assignments')

  await experiment.getByRole('button', { name: 'Start' }).click()
  await expect(experiment).toContainText('RUNNING')
  await experiment.getByRole('button', { name: 'Roll back' }).click()
  await expect(experiment).toContainText('ROLLED BACK')
  await expect(experiment.getByText('Control', { exact: true })).toBeVisible()
  await expect(experiment.getByText('Treatment', { exact: true })).toBeVisible()
  await page.screenshot({ path: testInfo.outputPath('experiments-desktop.png'), fullPage: true })
})


test('experiment controls do not overflow on mobile', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile-edge', 'This assertion targets mobile.')
  await page.goto('/app')
  await page.getByRole('tab', { name: 'Governance' }).click()

  await expect(page.getByLabel('Experiment name')).toBeVisible()
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  )
  expect(overflow).toBe(false)
  await page.screenshot({ path: testInfo.outputPath('experiments-mobile.png'), fullPage: true })
})