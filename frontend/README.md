# Vaultwork — Frontend (Module 9)

Next.js 15 (App Router) + TypeScript + Tailwind CSS + hand-authored
shadcn/ui-style components, built against the FastAPI backend in `../backend`.

## Local setup

```bash
cd frontend
npm install
cp .env.local.example .env.local   # point NEXT_PUBLIC_API_URL at your backend
npm run dev
```

Requires the backend running (`../backend`, see its README) — CORS is
already configured there for `http://localhost:3000`.

## Pages

| Route | Who | What |
|---|---|---|
| `/` | Anyone | Landing page |
| `/login`, `/register` | Anyone | Auth |
| `/client` | Client | List/create projects |
| `/client/projects/[id]` | Client | AI milestone generation, fund escrow, review submissions, approve/reject, raise disputes |
| `/freelancer` | Freelancer | Assigned projects, your account ID (for clients to assign you) |
| `/freelancer/projects/[id]` | Freelancer | Upload deliverables, submit milestones |
| `/admin` | Admin | Users, projects, dispute resolution (release/refund/dismiss) |

## Architecture

```
src/
  app/            # routes (App Router)
  components/
    ui/           # shadcn-style primitives: Button, Card, Input, Textarea,
                   # Label, Badge/StatusBadge, Spinner, EscrowSeal
    app-shell.tsx       # nav bar shared across dashboards
    role-guard.tsx      # redirects if not logged in / wrong role
    notification-bell.tsx
    fund-milestone-button.tsx  # Razorpay Checkout + dev-simulate fallback
  lib/
    api.ts          # typed fetch client, auto 401-refresh-and-retry
    auth-context.tsx # login/register/logout/session
    types.ts         # mirrors every backend Pydantic schema
    utils.ts         # cn(), formatMoney(), formatDate()
```

## Design decisions worth knowing about

- **Visual identity is deliberate, not default.** Dark navy/ledger palette
  (`canvas`/`surface`/`verify`/`milestone`/`alert` in `tailwind.config.ts`),
  Fraunces (display) + Inter (body) + IBM Plex Mono (amounts/IDs — a ledger
  reads more trustworthy in monospace). The signature element is
  `EscrowSeal` — a progress ring representing funds held vs. released,
  used on the landing hero and reusable anywhere a milestone's funding
  state needs a visual, not just a badge.
- **Fonts load via a runtime `<link>` tag in the root layout, not
  `next/font/google`.** `next/font/google` fetches font files at *build
  time* on the machine running `next build` - that build machine may not
  have unrestricted internet access (it didn't here). A `<link>` tag defers
  loading to the end user's browser, which always has real internet access.
  Functionally equivalent for users; more portable to build.
- **`FundMilestoneButton` is the one place this app depends on the backend
  having no real Razorpay account.** It calls `POST /milestones/{id}/fund`,
  and branches on the response's `is_mock` flag: real gateway loads
  Razorpay Checkout.js and opens it; mock gateway shows a labeled
  "Simulate payment (dev mode)" button hitting
  `POST /milestones/{id}/fund/dev-simulate` instead. Swapping in a real
  Razorpay account (setting `RAZORPAY_KEY_ID`/`SECRET` on the backend)
  changes this behavior with zero frontend code changes - `is_mock` just
  flips to `false`.
- **Assigning a freelancer needs their account ID, not a marketplace
  search.** The backend has no "browse freelancers" endpoint (that's a
  real product decision the backend README already flagged as out of
  scope). So the freelancer dashboard surfaces their own ID with a copy
  button, and the client's assign form takes that ID directly - a
  deliberately minimal but honest solution to what the API actually
  supports today, not a mocked-up search UI backed by nothing.
- **Notifications are polled, not pushed.** The bell polls
  `GET /notifications/unread-count` every 20s; the dropdown lazy-loads the
  list on first open. Matches the backend's persist-and-poll design rather
  than promising real-time delivery the API doesn't do.

## Verified

- `npx tsc --noEmit` - clean
- `npm run build` - clean, zero warnings
- `npm run lint` - clean
- Booted alongside the real backend (not mocked) and confirmed: landing/
  login/register pages render real server-side content, CORS preflight
  succeeds for `http://localhost:3000` -> backend, and every Decimal field
  in backend JSON responses (`amount`, `total_budget`, etc.) serializes as
  a string - matching this project's TypeScript types exactly, not assumed.

## What wasn't verified

No headless browser was available in the environment this was built in, so
click-through interaction (actually clicking "Generate milestones," opening
the notification dropdown, etc.) was not exercised - only build-time
correctness (types, lint, successful production build) and the parts
testable via HTTP (real SSR'd page content, CORS, API contract shapes).
Worth a manual click-through pass, or adding Playwright/Cypress, before
this goes further.

## Known npm audit findings

`npm audit` reports vulnerabilities in `sharp`/`postcss` bundled as
transitive dependencies *inside* Next.js's own build tooling - not
something this app calls directly, and not runtime-exploitable given how
this app uses Next.js (no `next/image` remote loading). `npm audit fix
--force` would downgrade Next.js to version 9, which is not the fix.
