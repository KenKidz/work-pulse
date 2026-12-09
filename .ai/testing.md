# WorkPulse — Testing strategy

> What "verified" means in this repo. Gates are commands, not opinions.

## Gates

| Gate | Command | Covers |
| --- | --- | --- |
| all | `make check` | every gate below except Deploy (that one has its own footprint, see its row) — PR / CI gate |
| fast | `make check-fast` | `check-api-fast` + `check-web` (no Docker) — fast local gate before finishing |
| API | `make check-api` | Ruff + Pyright + `uv run pytest` in `apps/api` (ADR 0006, incl. Docker integration) |
| API fast | `make check-api-fast` | Ruff + Pyright + `uv run pytest tests/unit tests/contract` (no Docker) |
| Web | `make check-web` | `tsc --noEmit` + ESLint + Vitest in `apps/web` |
| E2E | `make check-e2e` | Playwright against web + api + seeded dev db — part of `make check` since 2026-09-29 (decision 3) |
| Load | `make check-load` | k6 smoke: 60s at 25 check-ins/s + board reads, p95 < 300ms, 0 errors — part of `make check` since 2026-11-02 (ADR 0025) |
| Deploy | `make deploy-check` | kind proof: both images loaded, infra Ready, migration Job gates the app rollout, every workload Ready, single-replica assertion, login → check-in → board smoke — **not** part of `make check` (needs Docker + `kind`/`kubectl`, ~4 CPU / 8 GB RAM) |

Three-tier verification flow: run targeted domain/feature tests (`uv run pytest tests/unit/test_<domain>*`, `pnpm exec vitest run tests/<feature>/`) during the inner edit loop, `make check-fast` before finishing local tasks (plus `make check-api` when changing repositories, DB queries, or migrations), and `make check` for full PR/CI proof.

`make check` grows as phases land (contract validation, e2e, lint). Since
2026-11-03 the four functional gates above also run in GitHub Actions on every
PR and `main` push (`.github/workflows/ci.yml`, ADR 0026); only a fully green
`main` run publishes images. A gate that is in neither `make check` nor CI
protects nothing. `make deploy-check` is the deployment proof and stays a
manual, release-time command because of its cluster footprint; its runbook is
`ops/deploy/README.md`.

## Test levels

| Level | Where | Needs | Purpose |
| --- | --- | --- | --- |
| Unit | `apps/api/tests/unit` | nothing (no DB, no network) | domain services, policies, state machines, pure helpers |
| Integration | `apps/api/tests/integration` | PostgreSQL + ClickHouse (docker compose) | repositories, migrations, tenant scoping, routers end-to-end in-process; the reports projection suites use `clickhouse-test` |
| Contract | `apps/api/tests/contract` | OpenAPI + `contracts/events/*` | API shape and event payloads match the published contracts |
| Web | `apps/web/tests` | runner TBD (proposed: Vitest) | feature hooks/components, error states |
| E2E | `tests/e2e` | web + api + db | one feature, one user-visible flow, both surfaces |
| Performance | `tests/performance` | k6 + the dev stack (`make check-load`) | 60s at 25 check-ins/s + board reads: p95 < 300ms, zero errors |

## Mandatory rules

1. **Every feature**: happy path **and** at least one failure case on every
   surface it touches.
2. **Every domain**: a tenant-isolation test — data of tenant A is invisible to
   tenant B (expect 404, not 403).
3. **Every mutating feature**: an audit-entry assertion and a denied-role test.
4. `tests/unit` never requires PostgreSQL, Redis, Kafka, or network. If a unit
   test needs I/O, it belongs in integration.
5. **Time is injected.** Attendance, lateness and payroll tests use a clock
   parameter, never wall time; no `datetime.now()` inside assertions.
6. Seeds and fixtures are deterministic (fixed ids, fixed timestamps). Synthetic
   people only.
7. Assert behavior and stable error codes, not framework internals or log text.
8. A red gate blocks "done". Fix the cause, not the test — unless the test is
   wrong, and then say why in one sentence.

## What each layer must prove

- **Domain services** — business rules and invariants (duplicate check-in,
  cycle in department tree, transfer appends history, terminated employee cannot
  check in).
- **Policies** — who may do what (role matrix rows from `.ai/security.md`).
- **Repositories** — tenant scoping, pagination/filter correctness, no leaked
  connections.
- **Routers** — status codes, error shape `{"error": {"code", "message"}}`,
  request/response schemas.
- **Contracts** — every event emitted validates against its versioned schema;
  every route the web calls exists with the shape the UI expects.
- **Web features** — loading, empty, error states; no ad-hoc `fetch`.
- **E2E** — the flow a user actually performs (e.g. check in → appears on the
  manager board).

## Coverage expectations

- `domains/*/service.py` and `policies.py`: high — this is the product.
- Routers: thin, covered by contract/integration tests.
- Web: at least happy path + error state per feature once the runner is chosen.
- Coverage percentages are not a gate; untested business rules are.

## Decisions taken (2026-09-24)

1. **Web runner: Vitest + Testing Library** in `apps/web`, wired into
   `make check-web` alongside `tsc --noEmit`.
2. **Integration database: a dedicated `postgres-test` compose service** rather
   than testcontainers — simpler locally, no Docker-in-Docker, and
   `make check-api` can bring it up deterministically. The throwaway
   `clickhouse-test` service follows the same pattern (`make check-api` brings
   it up; ADR 0019).
3. **E2E: Playwright** in `tests/e2e/`, behind its own `make check-e2e`. It joins
   `make check` only once it is fast and stable enough to gate every change —
   a flaky gate gets ignored, which is worse than no gate.
   *(2026-09-29: joined `make check`. Three consecutive green runs of the full
   suite at ~20s each, 6 tests across all three features, no flakes; a gate
   this cheap belongs in front of every change.)*