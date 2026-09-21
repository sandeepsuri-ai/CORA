import { createRequire } from 'node:module'
import { mkdir, rename, rm } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const require = createRequire(new URL('../frontend/package.json', import.meta.url))
const { chromium } = require('@playwright/test')
const root = dirname(fileURLToPath(import.meta.url))
const outputDirectory = join(root, 'rawclips')
const baseUrl = process.env.CORA_RECORDING_URL ?? 'https://coratoken.azurewebsites.net'
const vscodeProofUrl = pathToFileURL(join(root, 'assets', 'vscode-cora-mcp-agent.png')).href

await mkdir(outputDirectory, { recursive: true })

const browser = await chromium.launch({ channel: 'msedge', headless: true })

async function record(name, action) {
  const temporaryDirectory = join(outputDirectory, `.recording-${name}`)
  await rm(temporaryDirectory, { recursive: true, force: true })
  await mkdir(temporaryDirectory, { recursive: true })
  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    deviceScaleFactor: 1,
    recordVideo: { dir: temporaryDirectory, size: { width: 1920, height: 1080 } },
  })
  const page = await context.newPage()
  await action(page)
  const video = page.video()
  await context.close()
  const sourcePath = await video.path()
  const destinationPath = join(outputDirectory, `${name}.webm`)
  await rm(destinationPath, { force: true })
  await rename(sourcePath, destinationPath)
  await rm(temporaryDirectory, { recursive: true, force: true })
  console.log(`Recorded ${destinationPath}`)
}

async function openProduct(page) {
  await page.goto(`${baseUrl}/app`, { waitUntil: 'networkidle' })
  await page.getByText('Simulated demo data', { exact: true }).waitFor()
  await page.waitForTimeout(700)
}

async function openCommercialSite(page) {
  await page.goto(baseUrl, { waitUntil: 'networkidle' })
  await page.getByRole('heading', { name: 'Spend less on AI, without guessing about quality.' }).waitFor()
  await page.waitForTimeout(700)
}

async function selectTab(page, name) {
  await page.getByRole('tab', { name, exact: true }).click()
  await page.waitForTimeout(650)
}

async function waitForVerifiedRun(page) {
  await page.getByText('Verified path complete', { exact: true }).waitFor({ timeout: 20000 })
  await page.getByRole('heading', { name: 'COMPLETED', exact: true }).waitFor()
}

try {
  await record('01WebsiteOverview', async page => {
    await openCommercialSite(page)
    await page.waitForTimeout(2500)
    await page.mouse.wheel(0, 520)
    await page.waitForTimeout(3000)
    await page.mouse.wheel(0, -520)
    await page.waitForTimeout(1400)
  })

  await record('02LiveVerifiedRequest', async page => {
    await openProduct(page)
    await selectTab(page, 'Playground')
    const prompt = page.locator('.composer textarea').first()
    await prompt.waitFor()
    await prompt.fill('')
    const ticketNumber = Math.floor(10000 + Math.random() * 90000)
    await prompt.pressSequentially(`Classify support ticket ${ticketNumber}: duplicate charge on my invoice`, { delay: 35 })
    await page.waitForTimeout(700)
    await page.getByRole('button', { name: 'Run with CORA', exact: true }).click()
    await waitForVerifiedRun(page)
    await page.waitForTimeout(9000)
  })

  await record('03QualityEscalation', async page => {
    await openProduct(page)
    await selectTab(page, 'Playground')
    await page.getByRole('button', { name: 'Hard: automatic escalation', exact: true }).click()
    await page.locator('.composer textarea').nth(1).fill(`Fresh deterministic demo run ${Date.now()}.`)
    await page.waitForTimeout(900)
    await page.getByRole('button', { name: 'Run with CORA', exact: true }).click()
    await waitForVerifiedRun(page)
    await page.waitForFunction(() => document.querySelectorAll('[aria-label="Attempts and verifier results"] article').length > 1)
    await page.waitForTimeout(5000)
    await page.getByRole('region', { name: 'Attempts and verifier results' }).scrollIntoViewIfNeeded()
    await page.waitForTimeout(7000)
  })

  await record('04LiveContextOptimization', async page => {
    await openProduct(page)
    await selectTab(page, 'Context')
    await page.getByRole('heading', { name: 'Compress the payload. Govern the model.' }).waitFor()
    await page.waitForTimeout(2500)
    await page.getByRole('button', { name: 'Optimize locally', exact: true }).click()
    await page.getByLabel('Context optimization decision').waitFor({ timeout: 15000 })
    await page.waitForTimeout(9500)
  })

  await record('05BenchmarkAndGovernance', async page => {
    await openProduct(page)
    await selectTab(page, 'Benchmark')
    await page.getByText('Quality gate passed', { exact: true }).waitFor({ timeout: 20000 })
    await page.waitForTimeout(8000)
    await selectTab(page, 'Governance')
    await page.getByRole('heading', { name: 'Govern every model decision.' }).waitFor()
    await page.waitForTimeout(7000)
  })

  await record('06Integrations', async page => {
    await openProduct(page)
    await selectTab(page, 'Integrations')
    await page.getByRole('heading', { name: 'Bring CORA to the workflow you already use.' }).waitFor()
    await page.waitForTimeout(6500)
    await page.mouse.wheel(0, 430)
    await page.waitForTimeout(4500)
  })

  await record('07VSCodeMCPAgent', async page => {
    await page.goto(vscodeProofUrl)
    await page.waitForTimeout(10500)
  })

  await record('08ProductClose', async page => {
    await openCommercialSite(page)
    await page.waitForTimeout(2500)
    await page.getByRole('link', { name: 'Run the live demo' }).focus()
    await page.waitForTimeout(5500)
  })
} finally {
  await browser.close()
}