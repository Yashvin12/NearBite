# NearBite Coding Standards

## General
- Use canonical domain terms from `GLOSSARY.md` across routes, schemas, functions, UI labels, and tests.
- Keep business rules inside deep domain modules (`backend/app/domain/`), not route handlers or React components.
- Never hardcode mess listings, fake ratings, or fabricated KPI numbers inside production API handlers. UI preview fixtures live strictly inside `frontend/src/data/previewCatalog.ts` until backend tickets `#2` and `#3` are wired.
- Validate all prices, discounts, item counts, dietary tags, and permissions on the backend.

## Backend (Python / FastAPI)
- Use Python 3.13+ typing, Pydantic v2 schemas, and SQLAlchemy 2.0 typed mappings.
- Domain modules accept injected ports (`LLMIntentExtractor`, `SpeechToTextPort`, `MenuOCRPort`, `CachePort`) rather than instantiating third-party SDKs directly.
- Every AI-driven mutation must pass through `PendingChangeProposal` and explicit owner approval before writing live tables, recording an `AuditLog`.
- Return structured HTTP errors (`detail` string + appropriate status code); never swallow exceptions silently.
- Tests live at module/API seams and assert observable behavior using independent expected values (never tautological recomputations).

## Frontend (Next.js / TypeScript / Tailwind)
- App Router with strict TypeScript; no `any` in application code.
- Icons exclusively from `@phosphor-icons/react` (no mixed icon packs, no emoji used as UI icons).
- **NearBite Brand Palette** (derived from approved product mockup):
  - Primary Accent (Terracotta Spice): `#B84A27` (hover `#9E3C1D`, soft surface `#F8EAE3`, subtle border `#EED4C7`)
  - Canvas & Surfaces: Warm Off-White `#FAF6F2`, Card White `#FFFFFF`, Border `#ECE3DA`
  - Text: Espresso Ink `#2B1B14`, Secondary Muted `#78675F`, Display Headline `#592A18`
  - Status Green (Open / Veg): `#1F7A46` on `#E6F4EC`
  - Rating Amber: `#D97706`
- **Typography**: `Lora` (warm serif, hero display heading only), `Plus Jakarta Sans` (all UI, cards, buttons, prices, navigation), `JetBrains Mono` (coupon codes / IDs) via `next/font/google`; `tabular-nums` on prices, distances, ratings, and counts.
- Mobile-first (`390px–430px` bottom navigation + clean desktop responsive shell with top header navigation).
- Always handle loading (skeleton), empty, and error states cleanly; accessible contrast (WCAG AA) and labelled form inputs.
- Keep interactive components lean leaf `'use client'` modules; keep API client calls centralized in `src/lib/api.ts`.
