---
name: workpulse-plan
description: >-
  Use this skill when turning an approved WorkPulse feature spec under
  .ai/features/ into an ordered, file-level implementation plan.
---

# WorkPulse Implementation Plan

Read the target feature spec under `.ai/features/<slug>.md` and produce an ordered implementation plan without modifying application code.

## Steps

1. Confirm all `## Decisions needed` in the spec are resolved. If any are open, stop and ask the user rather than guessing.
2. Restate the acceptance criteria and map each one to the changes that will satisfy it.
3. Run batched read-only repo lookups using CodeGraph (`codegraph explore "<symbols or question>"`) or the `research` subagent: locate the exact files, symbols, call paths, and existing patterns the plan will touch, and confirm they match what the spec assumes.
4. List ordered tasks. For each task, specify what changes, which files are touched, and how to verify it so `make check` stays green after every task.
5. If the feature spans frontend and backend, make the first task pin the API contract (routes, request/response shapes), then land backend, then frontend against it so surfaces cannot drift. Event contracts under `contracts/events/` must be written before any producer or consumer.
6. Call out risks, unknowns, and any architectural decision that deserves an ADR under `.ai/decisions/`.
7. Specify the test strategy: which tests are added or changed, which gate covers them (`make check-api`, `make check-web`, `tests/e2e/`), and the failure, tenant-isolation, and denied-role cases being covered.
8. Write the plan into the spec's `## Plan` section and set `Status: approved`.

Do not modify application code in this step.
