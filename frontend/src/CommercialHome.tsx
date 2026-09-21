import { type FormEvent, useEffect, useRef, useState } from 'react'
import { useAnimate } from 'motion/react-mini'
import {
  ArrowRight,
  BarChart3,
  Check,
  ChevronDown,
  Code2,
  FileCheck2,
  Gauge,
  GitBranch,
  LockKeyhole,
  Mail,
  Menu,
  Minimize2,
  Play,
  Route,
  ShieldCheck,
  X,
} from 'lucide-react'
import './CommercialHome.css'

const benchmarkDisclosure = 'Modeled result from CORA’s frozen simulated benchmark. Actual results depend on workload, models, provider pricing, and quality requirements.'

const workflow = [
  { number: '01', title: 'Optimize context', detail: 'Remove safe redundancy while preserving critical instructions, facts, identifiers, and evidence.', icon: Minimize2 },
  { number: '02', title: 'Select an execution plan', detail: 'Compare eligible models and strategies using cost, quality, latency, and policy constraints.', icon: Route },
  { number: '03', title: 'Verify the result', detail: 'Check whether the response satisfies the required quality threshold.', icon: FileCheck2 },
  { number: '04', title: 'Escalate or refuse', detail: 'Use a stronger model or the original context when optimization would put quality at risk.', icon: ShieldCheck },
]

const benefits = [
  { title: 'Reduce avoidable inference cost', detail: 'Coordinate model selection, safe context optimization, and complete execution-path accounting.' },
  { title: 'Protect response quality', detail: 'Make verification a required gate, with paid fallback when a lower-cost result does not pass.' },
  { title: 'Understand every decision', detail: 'Inspect selected and rejected candidates, binding constraints, verification, and cost decomposition.' },
  { title: 'Integrate without rewriting', detail: 'Keep familiar request shapes through an OpenAI-compatible API, SDKs, and MCP.' },
  { title: 'Keep control', detail: 'Set quality, cost, latency, provider, model-tier, retention, and tenant policies.' },
]

const sampleWorkloads = [
  { label: 'Routine request', title: 'Smaller model passes', status: 'Verified', detail: 'A lower-cost eligible model satisfies the required checks on its first attempt.', tone: 'verified' },
  { label: 'Repeated context', title: 'Redundancy removed safely', status: 'Optimized', detail: 'CORA compacts repeated input while retaining the accepted evidence needed to verify the answer.', tone: 'optimized' },
  { label: 'Quality miss', title: 'Candidate escalates', status: 'Fallback', detail: 'The candidate cost remains in the total before CORA pays for and verifies the stronger fallback.', tone: 'fallback' },
  { label: 'Unsafe change', title: 'Optimization refused', status: 'Original kept', detail: 'When evidence risk is too high, CORA keeps the original context instead of forcing a reduction.', tone: 'refused' },
]

const comparisons = [
  ['Direct large-model usage', 'Simplicity', 'Cost efficiency'],
  ['Prompt compression', 'Input tokens', 'Model choice and outcome verification'],
  ['Model routing', 'Model cost', 'Context optimization and complete fallback economics'],
  ['CORA', 'Cost per verified successful task', 'Requires workload-specific validation'],
]

const integrations = [
  ['OpenAI-compatible API', 'Available'],
  ['Python SDK', 'Available'],
  ['TypeScript SDK', 'Available'],
  ['MCP tools', 'Available'],
  ['Azure and OpenAI adapters', 'Optional'],
  ['Compression plugins', 'Optional'],
  ['Verification plugins', 'Optional'],
  ['VAEG research mode', 'Experimental'],
]

const trustControls = [
  ['Tenant and project isolation', 'Implemented'],
  ['Authenticated APIs', 'Implemented'],
  ['TLS production posture', 'Implemented'],
  ['Tamper-evident audit chains', 'Implemented'],
  ['Retention controls and trace redaction', 'Implemented'],
  ['Optimization refusal and quality gates', 'Implemented'],
  ['Customer workload validation', 'Controlled pilot'],
  ['Independent compliance certification', 'Not certified'],
]

const goodFit = [
  'AI applications with multiple available models',
  'RAG systems carrying large context',
  'Agents producing verbose tool output',
  'Coding agents processing logs and files',
  'Applications with measurable quality criteria',
  'Teams with material recurring inference spend',
]

const poorFit = [
  'Inference volume is very low',
  'Only one model is permitted',
  'Task quality cannot be evaluated',
  'Latency cannot accommodate verification',
  'The workload has no meaningful optimization opportunity',
]

const pilotSteps = [
  'Connect representative or replay traffic.',
  'Run CORA in shadow mode.',
  'Measure baseline cost and quality.',
  'Identify eligible workloads.',
  'Validate savings and failure cases.',
  'Enable optimization only after approval.',
]

function clamp(value: number, minimum: number, maximum: number) {
  return Math.min(maximum, Math.max(minimum, Number.isFinite(value) ? value : minimum))
}

function applyBasisPoints(cents: number, basisPoints: number) {
  return Number((BigInt(cents) * BigInt(basisPoints) + 5_000n) / 10_000n)
}

function formatMoney(cents: number) {
  const sign = cents < 0 ? '-' : ''
  return `${sign}$${(Math.abs(cents) / 100).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

function track(name: 'demo_started' | 'benchmark_opened' | 'roi_calculator_used' | 'pilot_cta_selected' | 'documentation_opened') {
  window.dispatchEvent(new CustomEvent('cora:product-event', { detail: { name } }))
}

export default function CommercialHome() {
  const [motionScope, animate] = useAnimate()
  const [menuOpen, setMenuOpen] = useState(false)
  const menuButtonRef = useRef<HTMLButtonElement>(null)
  const menuNavigationRef = useRef<HTMLElement>(null)
  const [monthlySpend, setMonthlySpend] = useState(10_000)
  const [eligibleTraffic, setEligibleTraffic] = useState(50)
  const [optimizationRate, setOptimizationRate] = useState(10)
  const [verificationOverhead, setVerificationOverhead] = useState(3)
  const [escalationRate, setEscalationRate] = useState(5)
  const [platformCost, setPlatformCost] = useState(0)
  const [emailDraft, setEmailDraft] = useState<string | null>(null)

  const monthlySpendCents = Math.round(clamp(monthlySpend, 0, 100_000_000) * 100)
  const eligibleSpendCents = applyBasisPoints(monthlySpendCents, Math.round(clamp(eligibleTraffic, 0, 100) * 100))
  const grossSavingsCents = applyBasisPoints(eligibleSpendCents, Math.round(clamp(optimizationRate, 0, 100) * 100))
  const verificationCostCents = applyBasisPoints(eligibleSpendCents, Math.round(clamp(verificationOverhead, 0, 100) * 100))
  const fallbackCostCents = applyBasisPoints(eligibleSpendCents, Math.round(clamp(escalationRate, 0, 100) * 100))
  const platformCostCents = Math.round(clamp(platformCost, 0, 100_000_000) * 100)
  const netSavingsCents = grossSavingsCents - verificationCostCents - fallbackCostCents - platformCostCents
  const breakEvenCents = grossSavingsCents - verificationCostCents - fallbackCostCents

  useEffect(() => {
    if (!menuOpen) return
    menuNavigationRef.current?.querySelector<HTMLAnchorElement>('a')?.focus()
    const closeOnEscape = (event: globalThis.KeyboardEvent) => {
      if (event.key !== 'Escape') return
      setMenuOpen(false)
      menuButtonRef.current?.focus()
    }
    document.addEventListener('keydown', closeOnEscape)
    return () => document.removeEventListener('keydown', closeOnEscape)
  }, [menuOpen])

  useEffect(() => {
    const root = motionScope.current as HTMLElement | null
    if (!root || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return

    animate('.commercial-header', { opacity: [0, 1], transform: ['translateY(-14px)', 'translateY(0px)'] }, { duration: 0.42, ease: 'easeOut' })
    root.querySelectorAll<HTMLElement>('.hero-copy-block > *').forEach((element, index) => {
      animate(element, { opacity: [0, 1], transform: ['translateY(22px)', 'translateY(0px)'] }, { duration: 0.55, delay: 0.08 + index * 0.09, ease: 'easeOut' })
    })
    animate('.execution-visual', { opacity: [0, 1], transform: ['translateX(28px)', 'translateX(0px)'] }, { duration: 0.6, delay: 0.16, ease: 'easeOut' })
    root.querySelectorAll<HTMLElement>('.execution-visual li').forEach((element, index) => {
      animate(element, { opacity: [0, 1], transform: ['translateX(18px)', 'translateX(0px)'] }, { duration: 0.36, delay: 0.36 + index * 0.08, ease: 'easeOut' })
    })
    animate('.hero-proof', { opacity: [0, 1], transform: ['translateY(28px)', 'translateY(0px)'] }, { duration: 0.52, delay: 0.72, ease: 'easeOut' })

    root.classList.add('motion-ready')
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return
        const target = entry.target as HTMLElement
        animate(target, { opacity: [0, 1], transform: ['translateY(30px)', 'translateY(0px)'] }, { duration: 0.62, ease: 'easeOut' })
        target.querySelectorAll<HTMLElement>('[data-motion-card]').forEach((card, index) => {
          animate(card, { opacity: [0, 1], transform: ['translateY(20px)', 'translateY(0px)'] }, { duration: 0.48, delay: 0.08 + index * 0.07, ease: 'easeOut' })
        })
        if (target.classList.contains('token-motion-band')) {
          target.querySelectorAll<HTMLElement>('.token-particle').forEach((particle, index) => {
            animate(particle, {
              opacity: [0, 1, 1, 0],
              transform: ['translateX(0px) scale(.72)', 'translateX(128px) scale(1)', 'translateX(310px) scale(.9)', 'translateX(440px) scale(.72)'],
            }, { duration: 3.8, delay: index * 0.34, repeat: Infinity, ease: 'linear' })
          })
        }
        observer.unobserve(target)
      })
    }, { rootMargin: '0px 0px -12% 0px', threshold: 0.08 })
    root.querySelectorAll('[data-motion-reveal]').forEach((element) => observer.observe(element))
    return () => observer.disconnect()
  }, [animate, motionScope])

  const closeMenu = () => setMenuOpen(false)
  const preparePilotEmail = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const lines = [
      `Name: ${form.get('name')}`,
      `Work email: ${form.get('email')}`,
      `Organization: ${form.get('organization')}`,
      `Role: ${form.get('role')}`,
      `Use case: ${form.get('useCase')}`,
      `Providers/models: ${form.get('providers')}`,
      `Monthly inference range: ${form.get('spendRange')}`,
      `Primary objective: ${form.get('objective')}`,
      `Deployment preference: ${form.get('deployment')}`,
      `Message: ${form.get('message') || 'Not provided'}`,
    ]
    setEmailDraft(`mailto:sandeepsuri@microsoft.com?subject=${encodeURIComponent('CORA workload assessment')}&body=${encodeURIComponent(lines.join('\n'))}`)
    track('pilot_cta_selected')
  }

  return (
    <div ref={motionScope} className="commercial-site">
      <div className="commercial-scroll-progress" aria-hidden="true" />
      <a className="commercial-skip" href="#main-content">Skip to main content</a>
      <header className="commercial-header">
        <a className="commercial-brand" href="#top" aria-label="CORA home" onClick={closeMenu}>
          <span><GitBranch size={20} /></span>
          <strong>CORA</strong>
          <small>Cost-Optimized Response Agent</small>
        </a>
        <button ref={menuButtonRef} className="commercial-menu" type="button" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'} aria-expanded={menuOpen} aria-controls="commercial-navigation" onClick={() => setMenuOpen((open) => !open)}>
          {menuOpen ? <X size={21} /> : <Menu size={21} />}
        </button>
        <nav ref={menuNavigationRef} id="commercial-navigation" className={menuOpen ? 'open' : ''} aria-label="Primary navigation">
          <a href="#product" onClick={closeMenu}>Product</a>
          <a href="#how-it-works" onClick={closeMenu}>How it works</a>
          <a href="#benchmark" onClick={() => { closeMenu(); track('benchmark_opened') }}>Benchmark</a>
          <a href="#trust" onClick={closeMenu}>Trust</a>
          <a href="#about" onClick={closeMenu}>About</a>
          <a href="#pilot" onClick={() => { closeMenu(); track('pilot_cta_selected') }}>Pilot</a>
          <a href="/app" onClick={closeMenu}>Product console</a>
        </nav>
        <a className="header-cta" href="/demo" onClick={() => track('demo_started')}><Play size={16} /> Run the demo</a>
      </header>

      <main id="main-content" tabIndex={-1}>
        <section id="top" className="commercial-hero" aria-labelledby="hero-title">
          <div className="hero-copy-block">
            <p className="commercial-kicker"><span /> Quality-aware inference control plane</p>
            <h1 id="hero-title">Spend less on AI,<br /><em>without guessing about quality.</em></h1>
            <p className="commercial-lede">CORA optimizes context, selects the lowest-cost capable model, verifies the result, and escalates only when quality requires it.</p>
            <div className="commercial-actions">
              <a className="button-primary" href="/demo" onClick={() => track('demo_started')}><Play size={17} /> Run the live demo</a>
              <a className="button-secondary" href="#pilot" onClick={() => track('pilot_cta_selected')}>Request a pilot <ArrowRight size={16} /></a>
            </div>
            <a className="evidence-link" href="#benchmark" onClick={() => track('benchmark_opened')}><BarChart3 size={15} /> View benchmark evidence</a>
            <p className="trust-line">OpenAI-compatible API <i /> Python and TypeScript SDKs <i /> MCP support</p>
          </div>

          <div className="execution-visual" role="img" aria-label="CORA receives a request, optimizes context, compares models, selects a lower-cost plan, verifies the response, and escalates when necessary">
            <i className="execution-scan" aria-hidden="true" />
            <header><span>Execution path</span><b>Policy: quality &gt;= 0.90</b></header>
            <ol>
              <li className="complete"><span>01</span><div><strong>Request received</strong><small>Prompt + context + constraints</small></div><Check size={17} /></li>
              <li className="complete"><span>02</span><div><strong>Context optimized</strong><small>Safe redundancy removed</small></div><Check size={17} /></li>
              <li className="compare"><span>03</span><div><strong>Candidates compared</strong><small>Small $ &nbsp; Medium $$ &nbsp; Large $$$</small></div><Gauge size={17} /></li>
              <li className="selected"><span>04</span><div><strong>Lower-cost plan selected</strong><small>Candidate: medium tier</small></div><ArrowRight size={17} /></li>
              <li className="verified"><span>05</span><div><strong>Response verified</strong><small>Required checks passed</small></div><ShieldCheck size={17} /></li>
              <li className="fallback"><span>06</span><div><strong>Escalation when needed</strong><small>Paid fallback stays in the total</small></div><Route size={17} /></li>
            </ol>
            <footer><span><i className="status-dot" /> Verified outcome</span><b>Complete path accounted</b></footer>
          </div>

          <div className="hero-proof" aria-label="Frozen benchmark summary">
            <span>Frozen simulated benchmark</span>
            <strong>26.78%</strong>
            <p>modeled reduction in cost per verified successful task</p>
            <a href="#benchmark">See the evidence <ChevronDown size={16} /></a>
            <small>{benchmarkDisclosure}</small>
          </div>
        </section>

        <section className="problem-band" aria-labelledby="problem-title" data-motion-reveal>
          <div className="section-intro">
            <p className="commercial-kicker">The hidden total</p>
            <h2 id="problem-title">Your AI bill is more than the price of one model call.</h2>
          </div>
          <div className="problem-copy">
            <p>Total inference cost includes oversized context, unnecessarily powerful models, retries, verification, failed responses, escalations, and duplicated tool output.</p>
            <strong>CORA accounts for the complete cost of reaching a verified result.</strong>
          </div>
          <div className="cost-ledger" aria-label="Complete inference cost components">
            {['Context', 'Candidate', 'Verification', 'Retries', 'Escalation', 'Verified result'].map((item, index) => <span key={item}><b>{String(index + 1).padStart(2, '0')}</b>{item}</span>)}
          </div>
        </section>

        <section className="token-motion-band" aria-labelledby="token-motion-title" data-motion-reveal>
          <div className="section-wrap token-motion-layout">
            <div className="token-motion-copy">
              <p className="commercial-kicker">Visible economics</p>
              <h2 id="token-motion-title">Watch tokens move through the complete decision path.</h2>
              <p>CORA can remove safe redundancy and choose a lower-cost capable model, but verification, retries, and fallback still consume tokens. The ledger keeps every attempt visible.</p>
              <div className="token-motion-legend"><span><i className="token-kept" /> Executed and counted</span><span><i className="token-optimized" /> Safely optimized</span><span><i className="token-guarded" /> Verification or fallback</span></div>
              <a className="text-link" href="/app#playground">Run your own request <ArrowRight size={15} /></a>
            </div>
            <div className="token-machine" role="img" aria-label="Illustrative token flow through context optimization, model routing, verification, fallback, and complete cost accounting">
              <header><span><i className="token-machine-mark">T</i> Token and cost flow</span><b>Illustrative, not a savings claim</b></header>
              <div className="token-track" aria-hidden="true">
                {['T', '$', 'T', 'T', '$', 'T', '$'].map((value, index) => <i className={`token-particle token-particle-${index + 1}`} key={`${value}-${index}`}>{value}</i>)}
              </div>
              <div className="token-stages">
                <article data-motion-card><span>01</span><strong>Request</strong><small>Prompt + context</small></article>
                <article data-motion-card><span>02</span><strong>Optimize</strong><small>Remove safe redundancy</small></article>
                <article data-motion-card><span>03</span><strong>Route</strong><small>Choose feasible capacity</small></article>
                <article data-motion-card><span>04</span><strong>Verify</strong><small>Retain guard costs</small></article>
                <article data-motion-card><span>05</span><strong>Ledger</strong><small>Count every attempt</small></article>
              </div>
              <footer><span>Tokens may decrease, match, or increase per request.</span><strong>Optimize the verified outcome.</strong></footer>
            </div>
          </div>
        </section>

        <section id="how-it-works" className="section-wrap workflow-section" aria-labelledby="workflow-title" data-motion-reveal>
          <div className="section-heading"><p className="commercial-kicker">How it works</p><h2 id="workflow-title">One control loop. Four governed decisions.</h2><p>Every stage exists to lower avoidable spend without hiding quality risk.</p></div>
          <div className="workflow-grid">
            {workflow.map(({ number, title, detail, icon: Icon }) => <article data-motion-card key={number}><span>{number}</span><Icon size={22} /><h3>{title}</h3><p>{detail}</p></article>)}
          </div>
        </section>

        <section id="product" className="product-band" aria-labelledby="product-title" data-motion-reveal>
          <div className="section-wrap">
            <div className="section-heading light"><p className="commercial-kicker">Complete-path optimization</p><h2 id="product-title">Optimize the outcome, not one line item.</h2><p>Compression and routing become more useful when verification, fallback economics, and policy are part of the same decision.</p></div>
            <div className="benefit-list">
              {benefits.map((benefit, index) => <article data-motion-card key={benefit.title}><span>{String(index + 1).padStart(2, '0')}</span><h3>{benefit.title}</h3><p>{benefit.detail}</p></article>)}
            </div>
          </div>
        </section>

        <section className="section-wrap sample-section" aria-labelledby="sample-title" data-motion-reveal>
          <div className="section-heading"><p className="commercial-kicker">Interactive proof</p><h2 id="sample-title">Try a sample workload.</h2><p>See the baseline, selected plan, context decision, verification, fallback, complete cost, and evidence type in the product.</p></div>
          <div className="sample-grid">
            {sampleWorkloads.map((sample) => <article data-motion-card key={sample.title}><small>{sample.label}</small><h3>{sample.title}</h3><span className={`sample-status ${sample.tone}`}>{sample.status}</span><p>{sample.detail}</p></article>)}
          </div>
          <a className="button-primary dark" href="/demo" onClick={() => track('demo_started')}><Play size={17} /> Run the demo</a>
        </section>

        <section className="comparison-band" aria-labelledby="comparison-title" data-motion-reveal>
          <div className="section-wrap">
            <div className="section-heading"><p className="commercial-kicker">Why CORA</p><h2 id="comparison-title">Beyond compression or routing alone.</h2><p>Compressors reduce context. Routers choose models. CORA plans, verifies, and accounts for the complete execution path.</p></div>
            <div className="comparison-table" role="table" aria-label="AI inference optimization approaches">
              <div className="comparison-row comparison-head" role="row"><span role="columnheader">Approach</span><span role="columnheader">What it optimizes</span><span role="columnheader">What may be missing</span></div>
              {comparisons.map((row) => <div className={`comparison-row ${row[0] === 'CORA' ? 'featured' : ''}`} role="row" key={row[0]}>{row.map((cell) => <span role="cell" key={cell}>{cell}</span>)}</div>)}
            </div>
          </div>
        </section>

        <section id="benchmark" className="benchmark-band" aria-labelledby="benchmark-title" data-motion-reveal>
          <div className="section-wrap benchmark-layout">
            <div className="benchmark-copy">
              <p className="commercial-kicker">Frozen simulated benchmark</p>
              <h2 id="benchmark-title">Savings that include the cost of being wrong.</h2>
              <p>CORA counts candidate attempts, verification, retries, escalation, and fallback before it reports the cost of a verified result.</p>
              <div className="benchmark-primary"><strong>26.78%</strong><span>modeled reduction in cost per verified successful task</span></div>
              <p className="benchmark-disclosure">{benchmarkDisclosure}</p>
              <p className="benchmark-caveat">Actual results will vary. A pilot is required to measure CORA on your workload.</p>
              <div className="commercial-actions">
                <a className="button-primary" href="/app#benchmark" onClick={() => track('benchmark_opened')}><BarChart3 size={17} /> Explore the benchmark</a>
                <a className="button-secondary light-button" href="#documentation" onClick={() => track('documentation_opened')}>Read methodology <ArrowRight size={16} /></a>
              </div>
            </div>
            <div className="benchmark-metrics">
              <article data-motion-card><strong>0%</strong><span>maximum final quality regression</span><small>Observed across matched frozen fixtures</small></article>
              <article data-motion-card><strong>5</strong><span>paid quality-guard fallbacks</span><small>Candidate and fallback costs retained</small></article>
              <article data-motion-card><strong>All</strong><span>attempts included</span><small>Candidate, verification, retry, and fallback</small></article>
              <article data-motion-card><strong>18</strong><span>frozen fixtures</span><small>Simulated demo data, not customer traffic</small></article>
            </div>
          </div>
        </section>

        <section className="section-wrap fit-section" aria-labelledby="fit-title" data-motion-reveal>
          <div className="section-heading"><p className="commercial-kicker">Workload qualification</p><h2 id="fit-title">Is CORA right for you?</h2><p>The best pilot candidates have recurring spend, more than one execution option, and a quality signal that can be tested.</p></div>
          <div className="fit-columns">
            <div data-motion-card><h3><Check size={20} /> Strong initial fit</h3><ul>{goodFit.map((item) => <li key={item}>{item}</li>)}</ul></div>
            <div data-motion-card><h3><X size={20} /> May not be the right fit yet</h3><ul>{poorFit.map((item) => <li key={item}>{item}</li>)}</ul></div>
          </div>
        </section>

        <section id="integrations" className="integrations-band" aria-labelledby="integrations-title" data-motion-reveal>
          <div className="section-wrap integrations-layout">
            <div className="section-heading"><p className="commercial-kicker">Integrations</p><h2 id="integrations-title">Keep the client contract. Change the execution path.</h2><p>Provider-neutral contracts keep model, compression, and verification choices replaceable. No vendor logos or implied partnerships.</p><a className="text-link" href="#documentation" onClick={() => track('documentation_opened')}>Read the documentation <ArrowRight size={15} /></a></div>
            <div className="integration-list">{integrations.map(([name, state]) => <div data-motion-card key={name}><strong>{name}</strong><span className={`integration-state ${state.toLowerCase().replace(' ', '-')}`}>{state}</span></div>)}</div>
          </div>
        </section>

        <section id="trust" className="section-wrap trust-section" aria-labelledby="trust-title" data-motion-reveal>
          <div className="section-heading"><p className="commercial-kicker">Security and trust</p><h2 id="trust-title">Built to prove savings, not merely claim them.</h2><p>Implemented controls are separated from pilot validation and independent certification.</p></div>
          <div className="trust-layout">
            <div className="trust-list">{trustControls.map(([name, state]) => <div key={name}><span>{name}</span><strong>{state}</strong></div>)}</div>
            <aside className="trust-note"><LockKeyhole size={28} /><h3>Evidence before claims</h3><p>Reproducible artifacts, deterministic Judge Mode, complete cost accounting, negative cases, and explicit limitations are the trust signals available today.</p><p>CORA does not claim SOC 2, ISO 27001, HIPAA, GDPR compliance, penetration testing, or independent certification.</p></aside>
          </div>
        </section>

        <section id="about" className="about-commercial-band" aria-labelledby="about-commercial-title" data-motion-reveal>
          <div className="section-wrap about-commercial-layout">
            <div className="about-commercial-copy">
              <p className="commercial-kicker">About CORA</p>
              <h2 id="about-commercial-title">An evidence-first control plane for AI inference.</h2>
              <p>CORA was built to answer a practical question: what did it cost to reach a response that actually passed the required quality checks? It combines context optimization, provider-neutral routing, verification, bounded recovery, and complete attempt accounting behind one policy core.</p>
              <p>The current public evidence is a frozen simulated benchmark, not customer or invoice proof. A permissioned shadow pilot is the next step for workload-specific validation.</p>
              <div className="about-commercial-actions"><a className="button-primary dark" href="/app#about"><Code2 size={17} /> View architecture</a><a className="button-secondary about-contact" href="mailto:sandeepsuri@microsoft.com"><Mail size={17} /> Contact Sandeep</a></div>
            </div>
            <div className="about-commercial-facts">
              <article data-motion-card><small>Core principle</small><strong>Quality is a hard gate</strong><p>Lower cost never overrides a required verifier or policy constraint.</p></article>
              <article data-motion-card><small>Architecture</small><strong>Provider-neutral by design</strong><p>FastAPI, OpenAI-compatible APIs, MCP, and SDKs share one routing core.</p></article>
              <article data-motion-card><small>Evidence boundary</small><strong>Losses remain visible</strong><p>Failed attempts, fallbacks, refusals, and negative savings are retained.</p></article>
              <article className="about-creator" data-motion-card><small>Created by</small><strong>Sandeep Suri</strong><a href="mailto:sandeepsuri@microsoft.com">sandeepsuri@microsoft.com</a></article>
            </div>
          </div>
        </section>

        <section id="roi" className="roi-band" aria-labelledby="roi-title" data-motion-reveal>
          <div className="section-wrap roi-layout">
            <div className="section-heading light"><p className="commercial-kicker">Local planning estimate</p><h2 id="roi-title">Model the economics without hiding the overhead.</h2><p>Adjust every assumption. Inputs stay in this browser and are never sent to CORA.</p><a className="text-link light-link" href="#roi-methodology">View calculator methodology <ChevronDown size={15} /></a></div>
            <div className="roi-tool">
              <div className="roi-inputs">
                <label>Estimated monthly LLM spend <span>USD</span><input aria-label="Estimated monthly LLM spend" type="number" min="0" step="100" value={monthlySpend} onChange={(event) => { setMonthlySpend(Number(event.target.value)); track('roi_calculator_used') }} /></label>
                <label>Eligible traffic <span>%</span><input aria-label="Eligible traffic percentage" type="number" min="0" max="100" step="1" value={eligibleTraffic} onChange={(event) => setEligibleTraffic(Number(event.target.value))} /></label>
                <label>Optimization rate <span>%</span><input aria-label="Optimization rate percentage" type="number" min="0" max="100" step="1" value={optimizationRate} onChange={(event) => setOptimizationRate(Number(event.target.value))} /></label>
                <label>Verification overhead <span>%</span><input aria-label="Verification overhead percentage" type="number" min="0" max="100" step="1" value={verificationOverhead} onChange={(event) => setVerificationOverhead(Number(event.target.value))} /></label>
                <label>Escalation rate <span>%</span><input aria-label="Escalation rate percentage" type="number" min="0" max="100" step="1" value={escalationRate} onChange={(event) => setEscalationRate(Number(event.target.value))} /></label>
                <label>Optional CORA/platform cost <span>USD</span><input aria-label="Optional CORA platform cost" type="number" min="0" step="100" value={platformCost} onChange={(event) => setPlatformCost(Number(event.target.value))} /></label>
              </div>
              <div className={`roi-results ${netSavingsCents < 0 ? 'negative' : ''}`} aria-live="polite">
                <p>Estimated monthly net savings</p><strong>{formatMoney(netSavingsCents)}</strong>
                <dl>
                  <div><dt>Gross savings</dt><dd>{formatMoney(grossSavingsCents)}</dd></div>
                  <div><dt>Verification and fallback</dt><dd>-{formatMoney(verificationCostCents + fallbackCostCents)}</dd></div>
                  <div><dt>Platform cost</dt><dd>-{formatMoney(platformCostCents)}</dd></div>
                  <div><dt>Annualized estimate</dt><dd>{formatMoney(netSavingsCents * 12)}</dd></div>
                  <div><dt>Break-even platform cost</dt><dd>{formatMoney(breakEvenCents)}</dd></div>
                </dl>
                <small>Estimate only. Zero and negative savings are valid outcomes.</small>
                <a href="#pilot" onClick={() => track('pilot_cta_selected')}>Validate this estimate with a workload pilot <ArrowRight size={15} /></a>
              </div>
              <details id="roi-methodology"><summary>Assumptions and methodology</summary><p>Eligible spend is monthly spend multiplied by eligible traffic. Gross savings applies the optimization rate. Verification and fallback apply their rates to eligible spend. Platform cost is then subtracted. Calculations use integer cents and basis points.</p></details>
            </div>
          </div>
        </section>

        <section id="pilot" className="section-wrap pilot-section" aria-labelledby="pilot-title" data-motion-reveal>
          <div className="pilot-copy">
            <p className="commercial-kicker">Design-partner engagement</p>
            <h2 id="pilot-title">CORA Optimization Pilot</h2>
            <p>Start in shadow mode. Measure first. Enable optimization only when your quality requirements are satisfied.</p>
            <ol>{pilotSteps.map((step, index) => <li key={step}><span>{index + 1}</span>{step}</li>)}</ol>
            <div className="pilot-pricing"><small>Pilot pricing</small><strong>Tailored to workload volume, deployment model, and verification requirements.</strong></div>
          </div>
          <form className="pilot-form" onSubmit={preparePilotEmail} aria-describedby="pilot-privacy">
            <h3>Request a workload assessment</h3>
            <div className="form-grid">
              <label>Name<input name="name" autoComplete="name" required /></label>
              <label>Work email<input name="email" type="email" autoComplete="email" required /></label>
              <label>Organization<input name="organization" autoComplete="organization" required /></label>
              <label>Role<input name="role" autoComplete="organization-title" required /></label>
              <label>Current AI use case<input name="useCase" required /></label>
              <label>Providers or models used<input name="providers" required /></label>
              <label>Monthly inference range<select name="spendRange" required defaultValue=""><option value="" disabled>Select a range</option><option>Under $5,000</option><option>$5,000-$25,000</option><option>$25,000-$100,000</option><option>Over $100,000</option><option>Prefer not to say</option></select></label>
              <label>Primary objective<select name="objective" required defaultValue=""><option value="" disabled>Select an objective</option><option>Reduce inference cost</option><option>Control response quality</option><option>Optimize context</option><option>Evaluate routing</option><option>Improve governance evidence</option></select></label>
              <label className="full-field">Deployment preference<select name="deployment" required defaultValue=""><option value="" disabled>Select a preference</option><option>Shadow replay</option><option>Customer-managed environment</option><option>Controlled hosted pilot</option><option>Not sure yet</option></select></label>
              <label className="full-field">Message <span>Optional</span><textarea name="message" rows={4} placeholder="Describe the workload at a high level. Do not include prompts, credentials, personal data, or customer content." /></label>
            </div>
            <label className="consent"><input name="consent" type="checkbox" required /><span>I agree to create an email containing these business details. I have not included sensitive prompts, credentials, personal data, or customer content.</span></label>
            <p id="pilot-privacy">This form has no lead-storage backend. It prepares an email in your mail client only after you submit.</p>
            <button className="button-primary dark" type="submit"><Mail size={17} /> Prepare assessment request</button>
            {emailDraft && <div className="email-ready" role="status"><Check size={18} /><span>Your request is ready. Review it before sending.</span><a href={emailDraft}>Open email draft <ArrowRight size={15} /></a></div>}
          </form>
        </section>

        <section id="documentation" className="documentation-band" aria-labelledby="documentation-title" data-motion-reveal>
          <div className="section-wrap documentation-layout">
            <div><p className="commercial-kicker">Documentation</p><h2 id="documentation-title">Inspect the system behind the claim.</h2><p>Open the working product to review architecture, benchmark methodology, unfavorable cases, optimization refusals, integrations, governance, and explicit limitations.</p></div>
            <div className="documentation-links">
              <a href="/app#about" onClick={() => track('documentation_opened')}><Code2 size={19} /><span><strong>Architecture</strong><small>Execution and provider design</small></span><ArrowRight size={16} /></a>
              <a href="/app#benchmark" onClick={() => track('benchmark_opened')}><BarChart3 size={19} /><span><strong>Benchmark evidence</strong><small>Methods, negative cases, provenance</small></span><ArrowRight size={16} /></a>
              <a href="/app#diagnostics" onClick={() => track('documentation_opened')}><ShieldCheck size={19} /><span><strong>Trust and limitations</strong><small>Controls, plugins, release boundary</small></span><ArrowRight size={16} /></a>
            </div>
          </div>
        </section>
      </main>

      <footer className="commercial-footer">
        <div className="commercial-brand"><span><GitBranch size={20} /></span><strong>CORA</strong><small>Quality-aware AI infrastructure that pays attention to the bill.</small></div>
        <p>Cost-Optimized Response Agent</p>
        <nav aria-label="Footer navigation"><a href="/demo">Demo</a><a href="/app">Product console</a><a href="#benchmark">Evidence</a><a href="#trust">Trust</a><a href="#about">About</a><a href="#pilot">Pilot</a></nav>
        <small>No customer, production, provider-invoice, certification, or universal-savings claim is made on this site.</small>
      </footer>
    </div>
  )
}