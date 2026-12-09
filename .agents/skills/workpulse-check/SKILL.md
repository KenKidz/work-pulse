---
name: workpulse-check
description: >-
  Use this skill when running WorkPulse verification gates (make check,
  check-api, check-web) and reporting per-surface verification status before
  claiming work is done.
---

# WorkPulse Verification Check

Verify the current change against WorkPulse quality gates and report exact results.

## Steps

1. Use tiered verification: run targeted domain/feature tests while iterating; run `make check-fast` before finishing local work (add `make check-api` when touching repositories, DB queries, or migrations); run `make check` for full PR/CI proof (on Windows, run `make` targets inside WSL per `AGENTS.md`). Report the exact result. If a gate fails, show the failing output and fix the cause — not the test — unless the test itself is wrong, in which case state why in one sentence.
2. Run `git status --short` and `git diff --stat` to confirm only intended files changed. Flag anything unrelated.
3. Against the relevant spec's acceptance criteria (if a spec is in scope), mark which ones now hold and tick them in `.ai/features/<slug>.md`.
4. Report honestly per surface (`api`, `web`, `events`, `e2e`): what passed, what changed, what remains unverified, and any failures. Criteria covered only by manual verification must be reported as manual/unverified, not as automated passes.
