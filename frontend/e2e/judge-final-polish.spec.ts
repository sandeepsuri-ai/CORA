import { expect, test } from '@playwright/test'

type SupersetEvidence = {
  metrics: {
    claimable_full_cora_vs_large_original_savings: number | null
    quality_regression_gate: { claim_suppressed: boolean }
  }
  items: { strategy: string; quality_guard?: { fallback_used: boolean } }[]
}

test.describe('Judge Mode final polish', () => {
  test('uses the commercial navy and cyan visual system', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-edge', 'Theme tokens are asserted once.')
    await page.goto('/demo')
    await expect(page.getByTestId('act-1')).toBeVisible()

    const theme = await page.evaluate(() => {
      const color = (selector: string, property: 'backgroundColor' | 'color') => {
        const element = document.querySelector<HTMLElement>(selector)
        if (!element) throw new Error(`Missing theme element: ${selector}`)
        return getComputedStyle(element)[property]
      }
      return {
        header: color('.judge-header', 'backgroundColor'),
        brand: color('.judge-brand > span', 'backgroundColor'),
        brandIcon: color('.judge-brand > span', 'color'),
        baseline: color('.judge-baseline-card', 'backgroundColor'),
      }
    })

    expect(theme).toEqual({
      header: 'rgb(6, 17, 28)',
      brand: 'rgb(94, 220, 242)',
      brandIcon: 'rgb(6, 17, 28)',
      baseline: 'rgb(10, 27, 45)',
    })
  })

  test('real proof route supports playback controls, evidence, and reset', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-edge', 'The proof execution is asserted once at 1280x720.')
    const consoleErrors: string[] = []
    const failedApiResponses: string[] = []
    const agentRuns: unknown[] = []
    page.on('console', message => { if (message.type() === 'error') consoleErrors.push(message.text()) })
    page.on('response', async response => {
      if (!response.url().includes('/api/v1/')) return
      if (response.status() >= 400) failedApiResponses.push(`${response.status()} ${response.url()}`)
      if (response.url().endsWith('/agent/run') && response.ok()) agentRuns.push(await response.json())
    })

    await page.goto('/demo')
    await expect(page.getByTestId('act-1')).toBeVisible()
    await page.getByRole('button', { name: 'Run proof', exact: true }).focus()
    await page.keyboard.press('Enter')
    await expect(page.getByTestId('act-2')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Pause trace playback' })).toBeVisible({ timeout: 30_000 })
    await page.getByRole('button', { name: 'Pause trace playback' }).click()
    await expect(page.getByText(/Paused at decision stage/)).toBeVisible()
    await page.getByRole('button', { name: 'Resume trace playback' }).click()
    await expect(page.getByText(/Proof 1 complete/)).toBeVisible({ timeout: 30_000 })

    await expect.poll(() => agentRuns.length).toBe(2)
    await expect(page.getByLabel('Trace-driven decision stages').locator(':scope > .reached')).toHaveCount(9)
    await expect(page.getByLabel('Trace-driven decision stages')).toContainText('Understand')
    await expect(page.getByLabel('Trace-driven decision stages')).toContainText('Expected cost')
    await expect(page.getByLabel('Trace-driven decision stages')).toContainText('Escalate')
    await expect(page.getByText('completed', { exact: true })).toBeVisible()

    await page.getByRole('tab', { name: /Evidence/ }).click()
    await expect(page.getByLabel('Baseline versus CORA evidence')).toContainText('all attempts')
    await expect(page.getByLabel('Selected and rejected alternatives')).toContainText(/Selected|Rejected/)
    await expect(page.getByLabel('Verification evidence')).toContainText('checks passed')
    await expect(page.getByLabel('All cost evidence and classification')).toContainText('Artifact evidence')

    await page.getByRole('button', { name: 'Reset proof' }).click()
    await expect(page.getByTestId('act-1')).toBeVisible()
    await expect(page.getByText('Ready to run the proof.')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Reset proof' })).toBeDisabled()
    expect(consoleErrors).toEqual([])
    expect(failedApiResponses).toEqual([])
  })

  test('five acts are keyboard operable and artifact-consistent', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-edge', 'Keyboard and artifact behavior are asserted once.')
    const evidenceResponse = page.waitForResponse(response => response.url().endsWith('/api/v1/evidence/superset') && response.ok())
    await page.goto('/demo')
    const artifact = await (await evidenceResponse).json() as SupersetEvidence

    const problemTab = page.getByRole('tab', { name: /Problem/ })
    await problemTab.focus()
    for (let act = 2; act <= 5; act += 1) {
      await page.keyboard.press('ArrowRight')
      await expect(page.getByTestId(`act-${act}`)).toBeVisible()
    }
    await expect(page.getByRole('tab', { name: /Impact/ })).toBeFocused()
    await page.keyboard.press('Home')
    await expect(problemTab).toBeFocused()

    await page.getByRole('tab', { name: /Trust/ }).click()
    const expectedFallbacks = artifact.items.filter(item => item.strategy === 'full_cora' && item.quality_guard?.fallback_used).slice(0, 5)
    await expect(page.getByLabel('Five quality guard fallbacks').locator('article')).toHaveCount(expectedFallbacks.length)
    await expect(page.getByLabel('Quality claim status')).toContainText(`${expectedFallbacks.length} quality-guard fallbacks`)
    const eligible = artifact.metrics.claimable_full_cora_vs_large_original_savings !== null
      && artifact.metrics.quality_regression_gate.claim_suppressed === false
    await expect(page.getByLabel('Quality claim status')).toContainText(eligible ? 'Eligible' : 'Suppressed')
  })

  test('1280x720 keeps every act reachable without page or panel overflow', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-edge', 'This is the required presenter viewport.')
    await page.setViewportSize({ width: 1280, height: 720 })
    await page.goto('/demo')
    for (let act = 1; act <= 5; act += 1) {
      await page.getByRole('tab').nth(act - 1).click()
      await expect(page.getByTestId(`act-${act}`)).toBeVisible()
      const fit = await page.evaluate(() => {
        const panel = document.querySelector<HTMLElement>('.judge-act')!
        const controls = document.querySelector<HTMLElement>('.judge-controls')!.getBoundingClientRect()
        return {
          pageWidth: document.documentElement.scrollWidth,
          viewportWidth: document.documentElement.clientWidth,
          pageHeight: document.documentElement.scrollHeight,
          viewportHeight: document.documentElement.clientHeight,
          panelOverflow: panel.scrollHeight - panel.clientHeight,
          controlsBottom: Math.round(controls.bottom),
        }
      })
      expect(fit.pageWidth).toBeLessThanOrEqual(fit.viewportWidth + 1)
      expect(fit.pageHeight).toBeLessThanOrEqual(fit.viewportHeight + 1)
      expect(fit.panelOverflow).toBeLessThanOrEqual(1)
      expect(fit.controlsBottom).toBeLessThanOrEqual(720)
    }
  })

  test('reduced motion removes meaningful transitions', async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-edge', 'Reduced motion is asserted once.')
    await page.emulateMedia({ reducedMotion: 'reduce' })
    await page.goto('/demo')
    const motion = await page.locator('.judge-progress span').evaluate(element => {
      const style = getComputedStyle(element)
      return { animation: style.animationDuration, transition: style.transitionDuration }
    })
    expect(parseFloat(motion.animation) || 0).toBeLessThanOrEqual(0.01)
    expect(parseFloat(motion.transition) || 0).toBeLessThanOrEqual(0.01)
  })
})