# Novelty Implementation Baseline Record

**Captured:** 2026-09-19 12:47:29 +05:30 / 07:17:29Z  
**Branch:** unborn `master`  
**Commit:** unavailable; repository has no commits or `HEAD`  
**Worktree:** all project files untracked; no staging or branch mutation performed

A dedicated research branch cannot isolate this workspace because untracked files are shared across branches and there is no commit to branch from. Runtime rollback uses the existing legacy planner and default-off VAEG configuration.

## Pre-change Critical Gate

| Command | Exit | Result | Duration |
|---|---:|---|---:|
| Focused backend VAEG/recovery/planner Pytest set | 0 | 40 passed, 0 failed, 0 skipped | 8.363 s |
| Context evidence `--check` | 0 | Fresh | 3.954 s |
| Superset evidence `--check` | 0 | Fresh | 4.077 s |
| Routing evidence `--check` | 0 | Fresh | 0.257 s |
| VAEG evidence `--check` | 0 | Fresh | 1.446 s |
| Frontend `npm run build` | 0 | Passed; Vite reported 3.96 s build | 13.789 s command |
| Frontend `npm run lint` | 0 | Passed | 1.245 s |
| `docker compose config --quiet` | 0 | Passed | 0.363 s |

No warnings or failures were reported.

## Authoritative Stable Evidence

The current final-polish report records 394 backend passes, 3 skips, 91.63% coverage, 31 frontend browser passes with 4 intentional skips, 20/20 repeated Judge Mode runs, and 26.78% modeled cost-per-verified-success reduction with zero final maximum quality regression after five paid quality-guard fallbacks. Those values remain historical evidence and are not rewritten by this implementation cycle.
