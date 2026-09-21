import { expect, test } from '@playwright/test'

test.beforeEach(({ page }, testInfo) => {
  void page
  test.skip(testInfo.project.name !== 'desktop-edge', 'Commercial interaction coverage runs once on desktop.')
})

test('commercial homepage communicates the product and evidence boundary', async ({ page }) => {
  const consoleErrors: string[] = []
  page.on('console', message => { if (message.type() === 'error') consoleErrors.push(message.text()) })

  await page.goto('/')

  await expect(page.getByRole('heading', { level: 1 })).toContainText('Spend less on AI')
  await expect(page.getByText('Quality-aware inference control plane')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Run the live demo' })).toHaveAttribute('href', '/demo')
  await expect(page.getByRole('heading', { name: 'Is CORA right for you?' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'An evidence-first control plane for AI inference.' })).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Primary navigation' }).getByRole('link', { name: 'About' })).toHaveAttribute('href', '#about')
  await expect(page.getByRole('link', { name: 'sandeepsuri@microsoft.com' })).toHaveAttribute('href', 'mailto:sandeepsuri@microsoft.com')
  await expect(page.getByLabel('Illustrative token flow through context optimization, model routing, verification, fallback, and complete cost accounting')).toBeVisible()
  await expect(page.getByText('Frozen simulated benchmark').first()).toBeVisible()
  await expect(page.locator('#benchmark').getByText('Modeled result from CORA’s frozen simulated benchmark. Actual results depend on workload, models, provider pricing, and quality requirements.')).toBeVisible()
  await expect(page.getByText('No customer, production, provider-invoice, certification, or universal-savings claim is made on this site.')).toBeVisible()
  expect(consoleErrors).toEqual([])
})

test('ROI calculator allows negative savings and uses all cost inputs', async ({ page }) => {
  await page.goto('/#roi')

  await expect(page.locator('.roi-results > strong')).toHaveText('$100.00')
  await page.getByLabel('Optional CORA platform cost').fill('250')
  await expect(page.locator('.roi-results > strong')).toHaveText('-$150.00')
  await page.getByLabel('Optimization rate percentage').fill('0')
  await expect(page.locator('.roi-results > strong')).toHaveText('-$650.00')
  await expect(page.getByText('Estimate only. Zero and negative savings are valid outcomes.')).toBeVisible()
})

test('pilot form validates consent and prepares a reviewable email without storage', async ({ page }) => {
  await page.goto('/#pilot')
  const form = page.getByRole('heading', { name: 'Request a workload assessment' }).locator('..')

  await form.getByLabel('Name').fill('Ada Lovelace')
  await form.getByLabel('Work email').fill('ada@example.com')
  await form.getByLabel('Organization').fill('Analytical Engines')
  await form.getByLabel('Role').fill('CTO')
  await form.getByLabel('Current AI use case').fill('Verified support automation')
  await form.getByLabel('Providers or models used').fill('Multiple approved providers')
  await form.getByLabel('Monthly inference range').selectOption({ label: '$25,000-$100,000' })
  await form.getByLabel('Primary objective').selectOption({ label: 'Reduce inference cost' })
  await form.getByLabel('Deployment preference').selectOption({ label: 'Shadow replay' })
  await form.getByRole('button', { name: 'Prepare assessment request' }).click()
  await expect(form.getByLabel(/I agree to create an email/)).toBeFocused()

  await form.getByLabel(/I agree to create an email/).check()
  await form.getByRole('button', { name: 'Prepare assessment request' }).click()
  await expect(form.getByText('Your request is ready. Review it before sending.')).toBeVisible()
  await expect(form.getByRole('link', { name: 'Open email draft' })).toHaveAttribute('href', /^mailto:/)
  await expect(form.getByText('This form has no lead-storage backend.')).toBeVisible()
})

test('commercial metadata and internal route links are present', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Spend less on AI')

  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', 'https://coratoken.azurewebsites.net/')
  await expect(page.locator('meta[property="og:image"]')).toHaveAttribute('content', /social-preview\.png$/)
  await expect(page.locator('script[type="application/ld+json"]')).toHaveCount(1)

  const internalPaths = await page.locator('a[href^="/"]').evaluateAll(links => [...new Set(links.map(link => (link as HTMLAnchorElement).getAttribute('href')))])
  expect(internalPaths).toEqual(expect.arrayContaining(['/demo', '/app', '/app#benchmark', '/app#about', '/app#diagnostics']))
})

test('Motion reveals sections and respects reduced-motion preference', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await page.goto('/')

  const site = page.locator('.commercial-site')
  const workflow = page.locator('#how-it-works')
  await expect(site).toHaveClass(/motion-ready/)
  await expect.poll(() => workflow.evaluate(element => getComputedStyle(element).opacity)).toBe('0')
  await workflow.scrollIntoViewIfNeeded()
  await expect.poll(() => workflow.evaluate(element => getComputedStyle(element).opacity)).toBe('1')

  const tokenFlow = page.locator('.token-motion-band')
  await tokenFlow.scrollIntoViewIfNeeded()
  const particle = tokenFlow.locator('.token-particle').first()
  const initialTransform = await particle.evaluate(element => getComputedStyle(element).transform)
  await page.waitForTimeout(400)
  await expect.poll(() => particle.evaluate(element => getComputedStyle(element).transform)).not.toBe(initialTransform)
  expect(await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1)).toBe(false)

  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.reload()
  await expect(site).not.toHaveClass(/motion-ready/)
  await expect(workflow).toBeVisible()
  const scanDuration = await page.locator('.execution-scan').evaluate(element => getComputedStyle(element).animationDuration)
  expect(parseFloat(scanDuration) || 0).toBeLessThanOrEqual(0.01)
})