import { useState } from 'react'
import './PublicPreview.css'

const docsUrl = 'https://github.com/sandeepsuri-ai/CORA/blob/main/docs/DEPLOYMENT.md#local-demo'
const evidenceUrl = 'https://github.com/sandeepsuri-ai/CORA/blob/main/docs/BENCHMARK_RESULTS.md#evidence-boundary'

const request = 'Return only the order ID.'
const orderId = 'C-1042'
const compactContext = `Order ID: ${orderId}\n${request}`

const examples = {
  repetition: {
    label: 'Remove repetition',
    before: `Order ID: ${orderId}\nOrder ID: ${orderId}\n${request}\n${request}`,
    after: compactContext,
    decision: 'Trim the repeat',
    reason: 'Remove the duplicate lines and keep both the order ID and the instruction.',
  },
  unchanged: {
    label: 'No change',
    before: compactContext,
    after: compactContext,
    decision: 'Keep the original',
    reason: 'There is nothing redundant to remove. The context stays exactly as written.',
  },
} as const

const exampleKeys = ['repetition', 'unchanged'] as const

export default function PublicPreview() {
  const [selected, setSelected] = useState<(typeof exampleKeys)[number]>('repetition')
  const example = examples[selected]
  const removed = example.before.length - example.after.length

  return (
    <div className="public-preview" id="public-preview">
      <a className="pp-skip" href="#preview-main">Skip to content</a>
      <header className="pp-header">
        <div className="pp-wrap pp-topbar">
          <a className="pp-brand" href="#public-preview">
            <svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
              <path d="m12 3 8 4.5-8 4.5-8-4.5L12 3Zm-8 9 8 4.5 8-4.5m-16 4.5 8 4.5 8-4.5" />
            </svg>
            <span>CORA</span>
          </a>
          <nav aria-label="Primary">
            <a href="#demo">Demo</a>
            <a href="#evidence">Evidence</a>
            <a href={docsUrl}>Docs <span aria-hidden="true">↗</span></a>
          </nav>
        </div>
      </header>

      <main id="preview-main" tabIndex={-1}>
        <section className="pp-hero" aria-labelledby="preview-title">
          <div className="pp-wrap pp-hero-layout">
            <div>
              <p className="pp-kicker">Static fabricated preview <span aria-hidden="true">/</span> Internal development only</p>
              <h1 id="preview-title">CORA trims context <span>when it makes sense.</span></h1>
              <p className="pp-lede">
                CORA is a mock-first prototype for comparing inference paths. It can keep the original or reject an
                optimization when quality or cost does not qualify. No live savings or production readiness is established.
              </p>
              <div className="pp-actions">
                <a className="pp-action pp-action-primary" href="#demo">Try the static demo <span aria-hidden="true">↓</span></a>
                <a className="pp-action pp-action-secondary" href="#evidence">See the evidence</a>
              </div>
            </div>
            <div className="pp-flow">
              <div className="pp-flow-header"><span>Request path</span><span>Conceptual</span></div>
              <ol role="list">
                <li><span aria-hidden="true">01</span><div><strong>Original context</strong><small>Instructions and supporting text</small></div></li>
                <li><span aria-hidden="true">02</span><div><strong>Check what can be trimmed</strong><small>Look for redundancy before rewriting</small></div></li>
                <li><span aria-hidden="true">03</span><div><strong>Send less or keep the original</strong><small>Make the decision visible</small></div></li>
              </ol>
            </div>
          </div>
        </section>

        <section id="demo" className="pp-wrap pp-section" aria-labelledby="demo-title">
          <p className="pp-kicker">01 <span aria-hidden="true">/</span> Static demo</p>
          <h2 id="demo-title">See what changes</h2>
          <p className="pp-intro">
            Switch between two built-in examples. These are illustrative, not benchmark cases: nothing is submitted,
            no model runs, and no token or cost savings are estimated here.
          </p>
          <div className="pp-demo">
            <div className="pp-case-bar">
              <div className="pp-case-group" role="group" aria-label="Example">
                {exampleKeys.map((key) => (
                  <button
                    key={key}
                    type="button"
                    aria-pressed={selected === key}
                    aria-controls="demo-comparison"
                    onClick={() => setSelected(key)}
                  >
                    {examples[key].label}
                  </button>
                ))}
              </div>
              <span className="pp-mini-label">Illustrative examples</span>
            </div>
            <div id="demo-comparison" className="pp-comparison">
              <div className="pp-context">
                <h3>Before</h3>
                <pre><code>{example.before}</code></pre>
              </div>
              <div className="pp-context">
                <h3>After</h3>
                <pre><code>{example.after}</code></pre>
              </div>
            </div>
            <div className="pp-result">
              <div className="pp-decision" role="status">
                <strong>{example.decision} · {removed} characters removed</strong>
                <p>{example.reason}{removed === 0 && ' No savings shown.'}</p>
              </div>
              <p className="pp-expected"><span>Expected answer (not generated)</span> <code>{orderId}</code></p>
            </div>
          </div>
        </section>

        <section id="evidence" className="pp-evidence" aria-labelledby="evidence-title">
          <div className="pp-wrap pp-section">
            <p className="pp-kicker">Recorded evidence <span aria-hidden="true">/</span> Simulated demo data</p>
            <h2 id="evidence-title">The full optimizer did not qualify</h2>
            <p className="pp-intro">
              The frozen comparison rejects full CORA. These are simulated demo data, not real models, customer
              outcomes or provider bills. Every failed, retried and escalated attempt stays in the estimates.
            </p>
            <dl className="pp-metrics">
              <div className="pp-metric">
                <dt>Designated evaluation: 16 cases</dt>
                <dd className="pp-metric-value">13/16 vs 16/16</dd>
                <dd>Full vs direct capable; 5.72% higher total estimated cost and 30.12% higher cost per pass</dd>
              </div>
              <div className="pp-metric">
                <dt>Pooled: all 24 cases</dt>
                <dd className="pp-metric-value">17/24 vs 24/24</dd>
                <dd>Full vs direct capable; 25.40% lower estimated total, but 5.32% higher cost per pass</dd>
              </div>
              <div className="pp-metric">
                <dt>Fabricated parser control: six cases</dt>
                <dd className="pp-metric-value">5/6 without inference</dd>
                <dd>The standalone parser gets the same five answers; local labor and compute cost remain unknown</dd>
              </div>
            </dl>
            <div className="pp-boundary">
              <h3>Decision: reject full CORA on this cohort</h3>
              <p>
                Fewer successes are not savings. Use the cheapest qualifying control, including a parser when it solves
                the task. Direct medium, incumbent, native cache and batch were not evaluated here.
              </p>
            </div>
            <h3>A separate, selected four-case example</h3>
            <p className="pp-intro">
              The CORA engine ran four synthetic exact-field extraction cases with optimization off and on,
              using the same deterministic local provider. These are recorded totals, not a live run of the preview.
            </p>
            <dl className="pp-metrics">
              <div className="pp-metric">
                <dt>Locally counted tokens</dt>
                <dd className="pp-metric-value">5,592 → 3,789</dd>
                <dd>Optimization off → on, input and output combined</dd>
              </div>
              <div className="pp-metric">
                <dt>Exact answers</dt>
                <dd className="pp-metric-value">4 of 4 → 4 of 4</dd>
                <dd>Correct in both runs on these four cases</dd>
              </div>
              <div className="pp-metric">
                <dt>Simulated cost</dt>
                <dd className="pp-metric-value">30.4% lower</dd>
                <dd>Status: simulated demo data, not a provider bill</dd>
              </div>
            </dl>
            <div className="pp-boundary">
              <h3>What this doesn’t show</h3>
              <p>
                No live model or provider billing was involved. These four cases do not override the rejected comparison,
                establish savings on real
                workloads or show that quality is preserved on other tasks.
              </p>
            </div>
            <a className="pp-text-link" href={evidenceUrl}>How CORA labels benchmark evidence <span aria-hidden="true">↗</span></a>
          </div>
        </section>
      </main>

      <footer className="pp-footer">
        <div className="pp-wrap pp-footer-layout">
          <div><strong>CORA</strong><p>Static public preview</p></div>
          <a className="pp-text-link" href={docsUrl}>Self-hosting docs on GitHub <span aria-hidden="true">↗</span></a>
        </div>
      </footer>
    </div>
  )
}
