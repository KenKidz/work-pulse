# WorkPulse — Conventions

> Code-level conventions. Authoritative siblings: `.ai/security.md` (roles,
> tenancy, PII, audit) and `.ai/testing.md` (gates, levels, mandatory rules).
> Root rules stay short in `AGENTS.md`; app-specific rules live in each app's
> `AGENTS.md`.

## Python — `apps/api`

- Environment and dependencies: **uv** (`uv sync`, `uv add`, `uv run`).
- Python 3.12+ (pinned in `.python-version`).
- Stack (ADR 0006): SQLAlchemy 2.0 async + `asyncpg` · Alembic · Pydantic v2 ·
  structlog · `uuid-utils` (UUIDv7 ids) · Ruff · Pyright · pytest +
  pytest-asyncio + httpx (`ASGITransport`) · plain `Depends` DI · stdlib
  `datetime`/`zoneinfo` (UTC, `timestamptz`).
- Commands: `uv run uvicorn app.main:app --reload` · `uv run pytest`.
- Domain module pattern — every domain package contains:

  | File            | Meaning                                              |
  | --------------- | ---------------------------------------------------- |
  | `models.py`     | persistence/domain model                             |
  | `schemas.py`    | input/output contracts                               |
  | `service.py`    | use cases (the only place business logic lives)      |
  | `repository.py` | data-access abstraction                              |
  | `events.py`     | domain events emitted by this domain                 |
  | `policies.py`   | business rules / authorization                       |
  | `exceptions.py` | domain-specific errors (`WorkPulseError` subclasses) |

- Routers translate HTTP → service calls. No business logic, no SQL, no Kafka in
  a router. Routers accept/return Pydantic schemas only — ORM models never cross
  the router boundary; repositories are the only code touching SQLAlchemy.
- Full async: `async def` from router → service → repository; sync-only
  libraries go through `anyio.to_thread` with a justification.
- Ids are UUIDv7 (`uuid-utils`) in PostgreSQL `uuid` columns; timestamps are
  timezone-aware UTC (`timestamptz`).
- Migrations (Alembic) are append-only: never edit a committed revision;
  autogenerate → review → meaningful revision message. New revisions must be
  **backward-compatible with the previously deployed image** (expand-only;
  breaking changes follow an expand → contract window across releases) —
  image rollback never rolls back schema.
- Logging is structlog with `request_id` and `tenant_id` bound; never PII.
- A domain never imports another domain's internals directly; go through its
  service or a shared interface.
- **Time is a parameter, not a global.** Services that judge lateness, workdays
  or payroll periods take a clock/`now` argument — never call
  `datetime.now()` inside business logic.
- Errors: subclass `app.shared.errors.WorkPulseError` with a stable `code`
  (`snake_case`, domain-prefixed: `employee_email_taken`).
- Shared plumbing in `app/shared/`: errors, logging, pagination, audit, identity.

## TypeScript — `apps/web`

- Next.js App Router, TypeScript strict (`+ noUncheckedIndexedAccess`).
- Stack (ADR 0005): Tailwind CSS v4 · shadcn/ui (Radix + `lucide-react` +
  `sonner`) · TanStack Query v5 · orval-generated `@workpulse/api-client` ·
  react-hook-form + zod · Zustand · dayjs (`utc` + `timezone`) · ESLint +
  Prettier · Vitest + Testing Library.
- `app/` contains **routes only** — pages compose features, no business logic.
- RSC-first: components are Server Components by default; `"use client"` only on
  interactive leaves, never at page/route level.
- One folder per feature under `features/<name>/`, mirroring
  `apps/api/app/domains/<name>/`:
  `components/`, `hooks/`, `api.ts`, `types.ts`, `utils.ts` (+ `schema.ts` for
  zod form schemas).
- `components/ui/` = shared shadcn primitives (generated into the repo, then
  owned); `hooks/` = cross-feature hooks; `lib/` = app utilities
  (`lib/datetime.ts` for dayjs).
- All HTTP goes through the generated `@workpulse/api-client/<tag>` modules
  (with schemas from `@workpulse/api-client/index.schemas`) — its mutator owns
  the base URL and `ApiError`; never ad-hoc `fetch`/axios in components.
- Server data lives only in the TanStack Query cache, keyed
  `[feature, ...scope, params]`; mutations invalidate by key. No shadow copies
  in component state or stores.
- Zustand stores are UI-only (filters, modals, selection), one per feature.
- **Debounce filter, search and sort inputs:** any control that refetches a list
  (search `q`, filter fields, sort order) is debounced (~300ms) before the query
  key changes — never one API call per keystroke. Discrete one-shot controls
  (select, toggle, date picker) apply immediately; a single change cannot storm
  requests. Shared hook: `hooks/use-debounced-value.ts`.
- Forms: react-hook-form + zod, schema colocated in the feature; the server
  stays the authority — map `ApiError.code` back to field errors.
- Time: the API contract is UTC ISO 8601 strings; convert only at render via
  dayjs (`lib/datetime.ts`); never raw `new Date(string)` arithmetic.
- Every data-fetching surface has loading, empty and error states; an
  `ApiError.code` maps to a user-visible message; mutation failures surface via
  toast (sonner).
- Route groups: `app/(dashboard)/` for the authenticated area, `app/(auth)/` for
  login/register.
- Naming: files `kebab-case.ts(x)` for non-component modules, `PascalCase.tsx`
  for components.
- UI rulebook: for anything visual in `apps/web/`, load the project skill
  `workpulse-ui` (`.kilo/skills/workpulse-ui/SKILL.md`) and follow it — design
  identity (tokens, type, radius), presentation rules, realtime/live surfaces,
  states, motion, copy, accessibility floor and pre-flight. It is the only UI
  skill needed for product work: it distills `ui-ux-pro-max`, `frontend-design`,
  `design-taste-frontend-v1` and `web-design-guidelines`, so those are not
  loaded for routine UI.
- Upstream escalation, only where `workpulse-ui` points there: one targeted
  `ui-ux-pro-max` search for a concern it does not cover · `frontend-design` for
  genuinely new art direction · `web-design-guidelines` + `ui-ux-pro-max
  --domain ux` for a formal UI review/audit · `design-taste-frontend` (v2)
  instead of it for marketing/landing surfaces.

### Presentation rules

Single source of truth: `.kilo/skills/workpulse-ui/SKILL.md` (loaded on-demand via `.agents/skills.json` for both Antigravity and Kilo Code). Do not duplicate control metrics, table/scrollbar rules, or card chrome here.

- shadcn/ui: load the `shadcn` skill when adding, updating or debugging
  components in `components/ui/` or composing shadcn primitives.
- Gates in `make check-web`: `tsc --noEmit` + ESLint + Vitest.

## Internationalization (i18n)

- `apps/web` is bilingual (English default, Vietnamese) through `next-intl`.
  The locale is the `wp_locale` cookie; URLs stay locale-agnostic.
- All user-facing copy — JSX text, `aria-label`, placeholder, `title`,
  validation message, toast, empty/error state, metadata — comes from
  `apps/web/messages/<locale>/<surface>.json`. No hardcoded English in
  components, schemas, label maps or error helpers.
- Client Components use `useTranslations` / `useLocale`; Server Components use
  `getTranslations` / `getLocale` / `getFormatter` from `next-intl/server`.
- Feature schemas are factories taking the translated validation copy:
  `departmentFormSchema((key) => t("...validation." + key))`. Error helpers
  take a translator and map stable API codes, never raw server text.
- Every catalog key exists in **both** locales; `tests/i18n/catalog.test.ts`
  enforces parity and non-empty values.
- Dates, numbers, percentages and money use `Intl` with the active locale.
  Pure helpers accept an explicit `locale` (e.g. `formatPayrollDate(value,
  locale)`); do not use a module-level locale.
- When adding a surface, add its JSON file to both `messages/<locale>/index.ts`
  files and to the feature spec.
- Tests render through `tests/mocks/next-intl.tsx`, which resolves the real
  English catalog; keep English assertions aligned with the catalog.

## API

- Prefix: `/api/v1`. One router module per domain:
  `apps/api/app/api/v1/<domain>.py`.
- Error shape (stable from day one):

  ```json
  { "error": { "code": "employee_email_taken", "message": "..." } }
  ```

- Pagination is uniform: `?page=&page_size=` in, `{"items": [...], "page": {...}}`
  out. `page_size` is clamped, never an error.
- Health: `GET /healthz` (liveness, no external dependencies). Readiness checks
  that depend on infrastructure get their own route when they exist.
- Identity in Phase 1 is the **dev identity**: `X-Tenant-Id`, `X-Actor-Id`,
  `X-Role` validated by a dependency in `app/dependencies.py`. Policies are
  written against it exactly as they will be against a real session (Phase 2).
- Full-stack changes pin the contract in the feature spec **before** code.

## Events — `contracts/events/`

- Every event uses the envelope: `contracts/events/common/event-envelope.v1.json`.
- Naming: type `attendance.checked_in`, file
  `contracts/events/attendance/attendance-checked-in.v1.json`.
- Changes are additive within a version. A breaking change gets a new version —
  `v1` and `v2` coexist while consumers migrate.
- Consumers must ignore unknown fields (forward compatibility) and deduplicate
  on `event_id` (idempotency).
- Payloads carry **identifiers and state**, never PII values.
- Contracts are written before producers/consumers, even if the bus arrives in a
  later phase (catalog: `.ai/domain.md`).

## Testing

Authoritative rules: `.ai/testing.md`. The conventions that affect file layout:

- `apps/api/tests/unit` — no I/O, no DB, no network.
- `apps/api/tests/integration` — real PostgreSQL, repositories + routers.
- `apps/api/tests/contract` — API shape and event payloads vs `contracts/`.
- `apps/web/tests` — feature tests (Vitest + Testing Library).
- `tests/e2e/` — cross-surface flows.
- Fixtures and seeds are deterministic and synthetic; never real people.

## Security

Authoritative rules: `.ai/security.md`. The conventions that affect code:

- Tenant scoping lives in **repositories** (`WHERE tenant_id = :tenant`), never
  in routers or services.
- Authorization lives in `domains/<name>/policies.py`; routers call it, the web
  app only hides UI.
- Cross-tenant reads return **404**, not 403.
- No PII in logs, error messages, event payloads, fixtures or analytics rows.
- Sensitive mutations write an audit entry via `app/shared/audit`.
- Secrets only via environment variables — `.env` is gitignored, keep
  `.env.example` current.

## Comments & documentation

- `.ai/` (specs, ADRs, conventions, security) is the **single source of truth**
  for domain rules, architecture, and product decisions — do not duplicate
  documentation inside source files.
- **Forbidden in code:** file/module header banners, class/function/method
  docstrings and JSDoc blocks (`"""..."""`, `/** ... */`), multi-line (`>= 2`
  lines) `#`/`//`/`/* */` comment blocks, decorative section dividers (`# ---`,
  `// ---`), references to ADRs/specs/phases/ACs (`ADR 00xx`, `Decision #`,
  `AC\d+`, `Phase \d`, `.ai/...`), and comments narrating what code does.
- **Allowed:** tooling/runtime directives (`noqa`, `type: ignore`, `pyright:`,
  `ruff:`, `pragma: no cover`, `fmt:`, `isort:`, `mypy:`, `pylint:`,
  `eslint-disable`, `eslint-enable`, `@ts-*`, `/// <reference`,
  `@vitest-environment`, `prettier-ignore`, `v8 ignore`, `istanbul ignore`,
  `c8 ignore`, `#!`, `coding[:=]`, `Makefile` `##` help targets) and rare
  single-line `why` comments for subtle non-obvious technical invariants.
- Enforced automatically by `.agents/hooks/post-tool-lint.mjs` and
  `.agents/hooks/stop-verify-gate.mjs`.

## Change hygiene

- One concern per change; the smallest diff that satisfies the plan.
- Docs move with code: spec status, `tasks/TODO.md`, and `.ai/` in the same change.
- Expensive-to-reverse decisions get an ADR in `.ai/decisions/`.
