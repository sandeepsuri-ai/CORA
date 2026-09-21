import { expect, test } from '@playwright/test'

test('plugin and trust diagnostics expose runtime states and limitations', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-edge', 'Runtime diagnostics are asserted once.')
  await page.goto('/app')

  await page.getByRole('tab', { name: 'Trust & plugins' }).click()
  await expect(page.getByRole('heading', { name: 'Providers, plugins, and trust controls.' })).toBeVisible()
  await expect(page.getByText('Audit chain valid')).toBeVisible()
  const diagnostics = page.getByLabel('Plugin and provider diagnostics')
  await expect(diagnostics).toContainText('Implementation')
  await expect(diagnostics).toContainText('Installed')
  await expect(diagnostics).toContainText('Enabled')
  await expect(diagnostics).toContainText('Data egress')
  await expect(diagnostics).toContainText(/Mocked|ready|Unavailable|Disabled/)
  await expect(page.getByLabel('Trust limitations')).toContainText('simulated demo data')
})

test('tabs support keyboard navigation and unknown routes fall back to overview', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop-edge', 'Keyboard and fallback behavior are asserted once.')
  await page.goto('/unknown-judge-route')

  await expect(page.getByRole('heading', { name: /Lower AI cost\. Preserve verified quality\./ })).toBeVisible()
  const overview = page.getByRole('tab', { name: 'Overview' })
  await expect(overview).toHaveAttribute('aria-selected', 'true')
  await overview.focus()
  await overview.press('ArrowRight')
  await expect(page.getByRole('tab', { name: 'Playground' })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByRole('tabpanel')).toHaveAttribute('aria-labelledby', 'tab-playground')
})

test('judge views remain error-free and within all configured viewports', async ({ page }) => {
  const consoleErrors: string[] = []
  const failedApiResponses: string[] = []
  page.on('console', message => {
    if (message.type() === 'error') consoleErrors.push(message.text())
  })
  page.on('response', response => {
    if (response.url().includes('/api/v1/') && response.status() >= 500) {
      failedApiResponses.push(`${response.status()} ${response.url()}`)
    }
  })

  await page.goto('/app')
  await expect(page.getByRole('heading', { name: /Lower AI cost\. Preserve verified quality\./ })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Run 3-minute proof' })).toBeVisible()
  await page.evaluate(async () => {
    await document.fonts.ready
    await new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve())))
  })
  expect(await overflowingElements(page)).toEqual([])

  await page.goto('/demo')
  await expect(page.getByRole('heading', { name: 'One expensive model is not a quality strategy.' })).toBeVisible()
  await page.evaluate(async () => {
    await document.fonts.ready
    await new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve())))
  })
  expect(await overflowingElements(page)).toEqual([])
  expect(consoleErrors).toEqual([])
  expect(failedApiResponses).toEqual([])
})

async function overflowingElements(page: import('@playwright/test').Page) {
  return page.evaluate(() => {
    const viewportWidth = document.documentElement.clientWidth
    if (document.documentElement.scrollWidth <= viewportWidth) return []
    return [...document.querySelectorAll<HTMLElement>('body *')]
      .filter(element => {
        const bounds = element.getBoundingClientRect()
        return bounds.right > viewportWidth + 1 || bounds.left < -1
      })
      .slice(0, 12)
      .map(element => `${element.tagName.toLowerCase()}.${element.className || '(no-class)'} [${Math.round(element.getBoundingClientRect().left)}, ${Math.round(element.getBoundingClientRect().right)}]`)
  })
}