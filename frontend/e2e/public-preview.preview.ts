import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { extname, join, resolve } from 'node:path'

const dist = resolve(process.env.CORA_PREVIEW_DIR || 'dist-preview')
const types = new Map([
  ['.html', 'text/html; charset=utf-8'],
  ['.js', 'text/javascript; charset=utf-8'],
  ['.css', 'text/css; charset=utf-8'],
  ['.svg', 'image/svg+xml'],
  ['.png', 'image/png'],
  ['.woff2', 'font/woff2'],
])

test('public demo is usable without a gateway or any external requests', async ({ context, page, request }, testInfo) => {
  const index = await readFile(join(dist, 'index.html'))
  const mount = testInfo.project.name === 'mobile' ? '/CORA' : ''
  const server = createServer(async (req, res) => {
    res.setHeader('Content-Security-Policy', "default-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
    res.setHeader('Cache-Control', 'no-store')
    res.setHeader('X-Content-Type-Options', 'nosniff')
    const url = req.url ?? ''
    if (!url.startsWith(`${mount}/`)) {
      res.writeHead(404).end()
      return
    }
    const path = url.slice(mount.length)
    if (path === '/') {
      res.setHeader('content-type', types.get('.html')!)
      res.end(index)
      return
    }
    const type = types.get(extname(path))
    if (!type || !/^\/assets\/[\w.-]+$/.test(path)) {
      res.writeHead(404).end()
      return
    }
    try {
      const body = await readFile(join(dist, path))
      res.writeHead(200, { 'content-type': type }).end(body)
    } catch (error) {
      const code = error instanceof Error && 'code' in error && error.code === 'ENOENT' ? 404 : 500
      res.writeHead(code).end()
      if (code === 500) console.error(error)
    }
  })
  await new Promise<void>((ready, reject) => {
    server.once('error', reject)
    server.listen(0, '127.0.0.1', ready)
  })
  try {
    const address = server.address()
    if (!address || typeof address === 'string') throw new Error('Preview test server has no loopback port.')
    const origin = `http://127.0.0.1:${address.port}`
    const base = `${origin}${mount}`
    const unexpected: string[] = []
    await context.route('**/*', (route) => {
      const target = new URL(route.request().url())
      if (target.origin === origin && (target.pathname === `${mount}/` || target.pathname.startsWith(`${mount}/assets/`))) {
        return route.continue()
      }
      unexpected.push(route.request().url())
      return route.abort()
    })
    await page.goto(`${base}/#demo`)
    await expect(page.getByRole('heading', { level: 1, name: /CORA/i })).toBeVisible()
    const evidence = page.locator('#evidence')
    await expect(evidence).toContainText('13/16 vs 16/16')
    await expect(evidence).toContainText('17/24 vs 24/24')
    await expect(evidence).toContainText('30.12% higher cost per pass')
    await expect(evidence).toContainText('5.32% higher cost per pass')
    await expect(evidence).toContainText('5/6 without inference')
    await expect(evidence).toContainText('Decision: reject full CORA on this cohort')
    await expect(evidence).toContainText('5,592')
    await expect(evidence).toContainText('3,789')
    await expect(evidence).toContainText(/simulated demo data, not a provider bill/i)
    await expect(page.getByRole('textbox')).toHaveCount(0)
    const demo = page.locator('#demo')
    const decision = demo.getByRole('status')
    await expect(decision).toContainText('Trim the repeat')
    const noChange = demo.getByRole('button', { name: 'No change' })
    await noChange.focus()
    await noChange.press('Enter')
    await expect(decision).toContainText('Keep the original')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      await page.evaluate(() => document.documentElement.clientWidth),
    )
    expect((await request.get(`${base}/app`)).status()).toBe(404)
    expect((await request.get(`${base}/api/v1/ready`)).status()).toBe(404)
    expect(unexpected).toEqual([])
  } finally {
    server.closeAllConnections()
    await new Promise<void>((done, fail) => server.close((error) => error ? fail(error) : done()))
  }
})
