# CORA Calibration Pre-Registration v2

**Frozen:** 2026-09-17  
**Permitted calibration data:** Eight `development` fixtures in `cora-v1`  
**Locked evidence data:** Sixteen `evaluation` fixtures; no fixture or expected output may be changed

## Hypotheses

1. A rewriting provider must transform source text instead of returning routing metadata or prompt instructions.
2. Summaries must preserve supplied evidence and obey the requested word limit deterministically.
3. Ad-quality evaluation must identify claims and actionability from the candidate text rather than emit a tier-only generic issue.
4. Medium-complexity tasks must use medium routing priors rather than low-complexity priors.

## Frozen implementation rules

- Rewriting extracts text after the final instruction delimiter, applies a versioned neutral-language substitution table, removes instruction text, and enforces any requested word limit.
- Summarization normalizes sentence whitespace and truncates only at a word boundary using the explicit prompt limit, defaulting to 30 words.
- Ad-quality output reports detected unsupported claims, CTA presence, a content score, and a specific recommendation.
- Route ranking uses the profile complexity key exactly when it is `low`, `medium`, or `high`.
- Mock pricing, fixture eligibility, expected answers, evaluator thresholds, and locked fixtures remain unchanged.

## Acceptance before unsealing evaluation

- Development rewriting output contains no model ID or instruction prefix.
- Development summaries are grounded and within their explicit limit.
- Development ad review references the supplied copy and gives a concrete recommendation.
- A medium profile calls the medium prior band.
- Existing backend tests pass.

After these conditions pass, code and tests are frozen before rerunning the locked benchmark and blinded proxy panel. Unfavorable results remain reportable.

## Context optimization study

**Frozen:** 2026-09-18  
**Dataset:** `cora-context-v1` version `1.1.0`  
**Dataset SHA-256:** `b45cdb19e7801c696693d01c891874181099b7dea0474d635738a77ef7cb2230`  
**Permitted calibration data:** Eight `development` fixtures  
**Locked evidence data:** Sixteen `evaluation` fixtures

The evaluation fixtures and expected answers are frozen before reporting. They cover
repetitive JSON, logs, code-search output, RAG, conversation history, dense prose,
complete numerical records, ad quality, policy review, contradictions, rare errors,
citations, output truncation, already-minified input, grammar, and security-sensitive
code.

### Preregistered arms

1. `large_original`: large model, original context, one attempt.
2. `large_compressed`: large model, fixed eligible compression, one attempt.
3. `cora_original`: adaptive CORA routing and recovery, compression disabled.
4. `full_cora`: adaptive context, model, output budget, verification, and recovery.

### Primary metric

Cost per verified successful task. Failed attempts remain in each arm's numerator.
Secondary metrics are success, quality, total tokens, latency, first-attempt success,
retry, restoration, escalation, and information-loss failures. All default evidence is
`simulated_demo`; no value is a provider invoice or production measurement.

### Reproduction

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m scripts.generate_context_evidence --check
```

The generated artifact is `backend/data/evidence/cora-context-evaluation-v1.json`.
It includes dataset/model/routing/evaluator hashes and all 64 paired fixture-arm rows.