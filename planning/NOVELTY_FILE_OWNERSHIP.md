# Novelty Implementation File Ownership

The repository has one uncommitted, entirely untracked worktree. Parallel writing is unsafe because Git cannot isolate or restore conflicting changes. Specialized subagents are read-only reviewers; the lead agent owns all edits and integration.

| Workstream | Primary ownership | Files | Conflict rule |
|---|---|---|---|
| Core algorithm and planner | Lead / planner reviewer | `backend/app/planning/planner.py`, `graph.py`, `nodes.py`, `backend/app/execution_planning.py` | No concurrent writes with integration work. |
| Context risk and restoration | Lead / context-risk reviewer | `backend/app/planning/protected_spans.py`, `backend/app/recovery.py`, focused tests | Engine changes are requested through lead. |
| Verification, uncertainty, escalation | Lead / uncertainty reviewer | `backend/app/planning/calibration.py`, `backend/app/verification.py`, `backend/app/engine.py` | Mandatory verifier authority may not change. |
| Experimental framework | Lead / experiment reviewer | `backend/scripts/generate_vaeg_evidence.py`, new experiment modules/tests, `research/experiments/**` | Frozen source fixtures are read-only. |
| API, SDK, trace | Lead | `backend/app/settings.py`, `schemas.py`, SDK source types, frontend API types | Judge Mode source is read-only unless promotion passes. |
| Independent validation | Read-only Explore subagent | Source, tests, artifacts, docs; writes only report through lead | Reviewer does not implement core feature. |
| Release safety and audit | Lead | `planning/**`, `audit/novelty-implementation/**`, README/known limitations if needed | Evidence is appended; unfavorable results are retained. |

## Protected Stable Files

Unless a test proves a required compatibility defect, do not alter:

- `frontend/src/JudgeDemo.tsx` and Judge styles;
- frozen benchmark fixture files;
- existing benchmark quality thresholds;
- provider adapters;
- cache and reference-store authorization contracts;
- database migrations;
- existing final-polish evidence artifacts.

## Rollback Ownership

Because there is no Git commit or tracked baseline, branch creation does not provide isolation. Runtime rollback is owned by `CORA_VAEG_MODE=legacy` and backward compatibility with `CORA_VAEG_ENABLED=false`. File-level rollback is documented by the final changed-file inventory; no destructive Git commands are authorized.
