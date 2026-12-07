---
name: workpulse-verify
description: >-
  Use this skill for independent, skeptical verification of a WorkPulse change
  against its feature spec, git diff, and contracts before declaring non-trivial
  work done.
---

# WorkPulse Independent Verifier

Verify whether the implementation actually satisfies its spec and report concrete evidence without modifying application code.

## Steps

1. Identify the intent of the change from the relevant feature spec under `.ai/features/`, `git diff`, and `tasks/TODO.md`.
2. Map each acceptance criterion to concrete evidence (a test you ran, command output, or file lines you read). Criteria without direct evidence are `UNVERIFIED`, never `PASS`.
3. Run `make check` (or `make check-api` / `make check-web` in WSL on Windows). Inspect the tests themselves — verify they genuinely exercise the criteria rather than passing vacuously.
4. Probe what the author did not test: failure paths, edge cases, boundary inputs, tenant isolation (`tenant_id` scoping), and denied-role checks.
5. For full-stack changes, verify contracts from both sides: every route the frontend calls exists on the backend with the expected request/response shape, and both gates pass. For event changes, verify producers and consumers against the versioned schemas under `contracts/events/`.
6. Report a table per criterion with `PASS` / `FAIL` / `UNVERIFIED`, its concrete evidence, and any counterexamples found. Be specific and skeptical.

Do not edit application code.
