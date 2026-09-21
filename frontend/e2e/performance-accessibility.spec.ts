import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import { resolve } from 'node:path'

test('development entry and watcher remain stable under static asset locks', async () => {
  const root = resolve(import.meta.dirname, '..')
  const [entry, viteConfig, playwrightConfig] = await Promise.all([
    readFile(resolve(root, 'src/main.tsx'), 'utf8'),
    readFile(resolve(root, 'vite.config.ts'), 'utf8'),
    readFile(resolve(root, 'playwright.config.ts'), 'utf8'),
  ])

  expect(entry).not.toMatch(/export const (App|CommercialHome|JudgeDemo)/)
  expect(viteConfig).toContain("ignored: ['**/public/social-preview.png']")
  expect(playwrightConfig).toContain('outputDir: join(tmpdir()')
})

const usableStateBudgetMs = 5_000

test.beforeEach(({ page }, testInfo) => {
  void page
  test.skip(testInfo.project.name !== 'desktop-edge', 'Release timing and keyboard smoke run once on desktop.')
})

test('main routes reach a usable state within budget', async ({ page }, testInfo) => {
  const measurements: Record<string, number> = {}

  await page.goto('/app', { waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('tabpanel', { name: 'Overview' })).toBeVisible()
  await expect(page.getByRole('tab', { name: 'Overview' })).toHaveAttribute('aria-selected', 'true')
  measurements['/app'] = await page.evaluate(() => Math.round(performance.now()))

  await page.goto('/demo', { waitUntil: 'domcontentloaded' })
  await expect(page.getByRole('button', { name: 'Run proof', exact: true })).toBeVisible()
  measurements['/demo'] = await page.evaluate(() => Math.round(performance.now()))

  console.log(`[usable-state] /app=${measurements['/app']}ms /demo=${measurements['/demo']}ms`)
  await testInfo.attach('usable-state-timing.json', {
    body: JSON.stringify(measurements, null, 2),
    contentType: 'application/json',
  })

  expect(measurements['/app']).toBeLessThan(usableStateBudgetMs)
  expect(measurements['/demo']).toBeLessThan(usableStateBudgetMs)
})

test('reduced motion keeps the dashboard usable without long animation', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/app')

  await expect(page.getByRole('tabpanel', { name: 'Overview' })).toBeVisible()
  expect(await page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches)).toBe(true)

  const animationDurationMs = await page.locator('.overview-heading').evaluate((element) => {
    const duration = getComputedStyle(element).animationDuration.split(',')[0]
    return Number.parseFloat(duration) * (duration.endsWith('ms') ? 1 : 1_000)
  })
  expect(animationDurationMs).toBeLessThanOrEqual(0.02)
})

test('dashboard tabs support arrow, Home, and End keys', async ({ page }) => {
  await page.goto('/app')

  const overview = page.getByRole('tab', { name: 'Overview' })
  const playground = page.getByRole('tab', { name: 'Playground' })
  const about = page.getByRole('tab', { name: 'About CORA' })

  await overview.focus()
  await page.keyboard.press('ArrowRight')
  await expect(playground).toBeFocused()
  await expect(playground).toHaveAttribute('aria-selected', 'true')

  await page.keyboard.press('End')
  await expect(about).toBeFocused()
  await expect(about).toHaveAttribute('aria-selected', 'true')

  await page.keyboard.press('Home')
  await expect(overview).toBeFocused()
  await expect(overview).toHaveAttribute('aria-selected', 'true')
})