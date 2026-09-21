import { expect, test } from '@playwright/test'
import { resolve } from 'node:path'

const appTabs = ['Overview', 'Playground', 'Context', 'Benchmark', 'Integrations', 'Governance', 'Trust & plugins', 'About CORA']

test('commercial homepage fits every configured viewport', async ({ page }, testInfo) => {
  const consoleErrors: string[] = []
  page.on('console', message => { if (message.type() === 'error') consoleErrors.push(message.text()) })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')

  await expect(page.getByRole('heading', { level: 1 })).toContainText('Spend less on AI')
  await expect(page.getByRole('main')).toBeVisible()
  await expect(page.getByRole('contentinfo')).toBeVisible()
  expect(await hasPageOverflow(page), `Commercial home overflowed in ${testInfo.project.name}`).toBe(false)

  if (testInfo.project.name === 'mobile-edge') {
    const trigger = page.getByRole('button', { name: 'Open navigation' })
    await trigger.click()
    await expect(page.getByRole('navigation', { name: 'Primary navigation' })).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(trigger).toBeFocused()
    await expect(trigger).toHaveAttribute('aria-expanded', 'false')
    await trigger.click()
    await page.getByRole('link', { name: 'Product', exact: true }).click()
    await expect(trigger).toHaveAttribute('aria-expanded', 'false')
  }

  await page.locator('#main-content').evaluate(element => (element as HTMLElement).focus())
  await page.evaluate(() => window.scrollTo(0, 0))

  const transitionDurationMs = await page.locator('.commercial-header').evaluate(element => {
    const duration = getComputedStyle(element).transitionDuration.split(',')[0]
    return Number.parseFloat(duration) * (duration.endsWith('ms') ? 1 : 1_000)
  })
  expect(transitionDurationMs).toBeLessThanOrEqual(0.02)
  await page.screenshot({ path: resolve('../audit/commercial-website/screenshots', `home-${testInfo.project.name}.png`), fullPage: true, animations: 'disabled' })
  expect(consoleErrors).toEqual([])
})

test('all product and Judge views fit the configured viewport', async ({ page }, testInfo) => {
  const consoleErrors: string[] = []
  const failedApiResponses: string[] = []
  page.on('console', message => { if (message.type() === 'error') consoleErrors.push(message.text()) })
  page.on('response', response => {
    if (response.url().includes('/api/v1/') && response.status() >= 400) {
      failedApiResponses.push(`${response.status()} ${response.url()}`)
    }
  })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/app')
  await expect(page.getByText('CORA evidence and diagnostics loaded.')).toBeVisible({ timeout: 20_000 })

  for (const tab of appTabs) {
    if (testInfo.project.name === 'mobile-edge') {
      await page.getByRole('button', { name: 'Open navigation' }).click()
    }
    await page.getByRole('tab', { name: tab, exact: true }).click()
    await expect(page.getByRole('tabpanel', { name: tab })).toBeVisible()
    await page.evaluate(() => window.scrollTo(0, 0))
    if (testInfo.project.name === 'mobile-edge') {
      await expect(page.getByRole('button', { name: 'Open navigation' })).toHaveAttribute('aria-expanded', 'false')
    }
    expect(await hasPageOverflow(page), `${tab} overflowed in ${testInfo.project.name}`).toBe(false)
    await page.screenshot({ path: testInfo.outputPath(`${slug(tab)}.png`), animations: 'disabled' })
  }

  await page.goto('/demo')
  await expect(page.getByText(/cora-superset-v1 v1\.1\.0/i)).toHaveText(/cora-superset-v1 v1\.1\.0/i, { timeout: 20_000 })
  for (let act = 1; act <= 5; act += 1) {
    await page.getByRole('tab').nth(act - 1).click()
    await expect(page.getByTestId(`act-${act}`)).toBeVisible()
    expect(await hasPageOverflow(page), `Judge act ${act} overflowed in ${testInfo.project.name}`).toBe(false)
    await page.screenshot({ path: testInfo.outputPath(`judge-act-${act}.png`), animations: 'disabled' })
  }

  expect(consoleErrors).toEqual([])
  expect(failedApiResponses).toEqual([])
})

test('mobile product navigation traps focus and restores it on Escape', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'mobile-edge', 'This behavior is specific to the mobile navigation drawer.')
  await page.goto('/app')

  const trigger = page.getByRole('button', { name: 'Open navigation' })
  await trigger.click()
  await expect(page.getByRole('tab', { name: 'Overview' })).toBeFocused()
  await page.keyboard.press('Shift+Tab')
  await expect(page.getByRole('tab', { name: 'About CORA' })).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Open navigation' })).toBeFocused()
  await expect(page.getByRole('button', { name: 'Open navigation' })).toHaveAttribute('aria-expanded', 'false')

  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('tab', { name: 'Playground' }).click()
  await expect(page.getByRole('tabpanel', { name: 'Playground' })).toBeVisible()
  await expect(page.getByLabel('CORA execution progress').locator('li')).toHaveCount(8)
  await page.getByText('Advanced settings', { exact: true }).click()
  await expect(page.getByLabel('Latency target (ms)')).toBeVisible()
})

async function hasPageOverflow(page: import('@playwright/test').Page) {
  return page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1)
}

function slug(value: string) {
  return value.toLowerCase().replaceAll(' ', '-').replaceAll('&', 'and')
}