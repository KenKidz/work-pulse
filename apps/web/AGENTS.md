# WorkPulse Web — local rules

Next.js App Router + TypeScript (strict). The root `/AGENTS.md` rules still apply.
Stack and rationale: ADR 0005 (`.ai/decisions/0005-frontend-stack.md`).

## Stack

Tailwind CSS v4 · shadcn/ui (Radix + lucide-react + sonner) · TanStack Query v5 ·
orval-generated `@workpulse/api-client` · react-hook-form + zod · Zustand ·
dayjs (`utc` + `timezone`) · next-intl (en + vi) · Recharts (Reports charts only) ·
ESLint + Prettier ·
Vitest + Testing Library.

## Commands

pnpm workspace member — `pnpm install` runs from the repo root (`make install`).

| Command              | Purpose                                                         |
| -------------------- | --------------------------------------------------------------- |
| `pnpm install`       | install workspace dependencies (from the repo root)             |
| `pnpm run dev`       | dev server on :3000                                             |
| `pnpm run typecheck` | TypeScript gate used by `make check`                            |
| `pnpm run lint`      | ESLint gate used by `make check`                                |
| `pnpm run format`    | Prettier write                                                  |
| `pnpm run test`      | Vitest run (gate) · `pnpm run test:watch` for dev               |
| `pnpm run gen:api`   | regenerate `@workpulse/api-client` (needs `make gen-api` first) |
| `pnpm run build`     | production build                                                |

## Layout

- `app/` — routes only (App Router mirrors the URL structure)
- `app/(auth)/` — login/register route group
- `app/(dashboard)/` — authenticated-area route group
- `app/providers.tsx` — QueryClientProvider + Toaster (client boundary)
- `i18n/` — locale config, cookie action and request-scoped catalog loaders
- `messages/en|vi/` — one JSON catalog per surface; both locales must match
- `features/<name>/` — feature logic, mirroring `apps/api/app/domains/<name>/`
- `components/ui/` — shared shadcn primitives (generated, then owned)
- `lib/` — app utilities (`lib/datetime.ts` = dayjs)
- `hooks/` — cross-feature hooks
- `../../packages/api-client/src/` — generated per-tag client modules (`<tag>.ts` + `index.schemas.ts`, do not hand-edit)

## Rules

- No business logic in `app/` — pages compose features.
- One feature = one folder under `features/`; new feature = spec in
  `.ai/features/<name>.md` first.
- All HTTP goes through `@workpulse/api-client/<tag>` (with types from
  `@workpulse/api-client/index.schemas`) — never ad-hoc `fetch`/axios in
  components. Regenerate (`make gen-api`), don't hand-edit generated code.
- Server data lives only in the Query cache; Zustand is UI-only state.
- Debounce filter, search and sort inputs (~300ms) before refetching — never one
  API call per keystroke. Details: `.ai/conventions.md` (TypeScript section).
- Forms: react-hook-form + zod, schema colocated in the feature.
- Times: UTC ISO 8601 from the API; render with `Intl` (or the feature date
  helper) using the active locale. Never hardcode English month names.
- `"use client"` only on interactive leaves; Server Components by default.
- i18n: every user-facing string, `aria-label`, placeholder, validation
  message, toast, empty/error state and metadata title lives in
  `messages/<locale>/`. Client Components use `useTranslations`, Server
  Components `getTranslations`; add keys to **both** catalogs (the parity test
  fails otherwise). Locale is the `wp_locale` cookie, never a URL segment.
  `tests/mocks/next-intl.tsx` resolves the real English catalog for Vitest.
- Strict TypeScript; no new dependencies without a spec.
- pnpm's strict `node_modules`: declare every package you import in
  `apps/web/package.json` — no relying on hoisted transitive deps.
- Presentation rules for the control language (button/input/select), cards,
  list tables, row actions, filters, dialogs and mono data labels live in
  `.kilo/skills/workpulse-ui/SKILL.md`.
- `.ai/` docs are the single source of truth: no JSDoc, file banners, section
  dividers, ADR/spec references, or multi-line comments in TS/TSX/CSS — keep
  only tooling directives (`eslint-disable`, `@ts-*`, `/// <reference`,
  `@vitest-environment`) or at most a single brief line for a genuinely
  non-obvious technical invariant.

<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->
