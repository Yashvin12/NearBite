# NearBite

**Affordable Food. Nearby Messes. Smarter Management.**

AI-powered hyperlocal food discovery and mess management platform connecting **Customers**, **Mess Owners**, and **Regional Administrators**.

## Current Status

| Layer | Status | Details |
| --- | --- | --- |
| Domain docs & ADRs | Done | [GLOSSARY.md](./GLOSSARY.md), [CODING_STANDARDS.md](./CODING_STANDARDS.md), [`docs/adr/`](./docs/adr/) |
| Implementation Spec & Tickets | Published | GitHub Spec [#1](https://github.com/Yashvin12/NearBite/issues/1) with sub-issues [#2](https://github.com/Yashvin12/NearBite/issues/2)–[#7](https://github.com/Yashvin12/NearBite/issues/7) |
| Customer Discovery Frontend (UI) | Preview Ready | Next.js App Router + Tailwind CSS v4 + `@phosphor-icons/react` matching the NearBite mobile-first mockup |
| Backend (FastAPI + PostGIS + Redis) | Open for team | Tracked in [#2](https://github.com/Yashvin12/NearBite/issues/2) |
| Live Discovery, PricingEngine & Map | Open for team | Tracked in [#3](https://github.com/Yashvin12/NearBite/issues/3) |
| Orders, Subscriptions, QR & Reviews | Open for team | Tracked in [#4](https://github.com/Yashvin12/NearBite/issues/4) |
| Mess Owner AI Portal (Whisper/OCR) | Open for team | Tracked in [#5](https://github.com/Yashvin12/NearBite/issues/5) |
| Regional Admin Portal & Anomaly Alerts | Open for team | Tracked in [#6](https://github.com/Yashvin12/NearBite/issues/6) |
| NL Search, Forecasting & Hardening | Open for team | Tracked in [#7](https://github.com/Yashvin12/NearBite/issues/7) |

> **Preview Data Note:** Until backend tickets `#2` and `#3` are merged, the frontend reads from `frontend/src/data/previewCatalog.ts` through the `src/lib/api.ts` seam. Setting `NEXT_PUBLIC_API_URL` switches discovery calls directly to FastAPI `/api/discovery`.

## Quick Start (Frontend)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` (best experienced in both mobile viewport `390px` and desktop!).

### Implemented Routes

- `/` — Home discovery: locality selector (`Deccan`, `Kothrud`, etc.), search, meal category chips, Smart Thali quick action (`Veg · ≤ ₹90 · 5+ items`), featured banner, and Popular near you
- `/search` & `/messes` — Coupon-aware listing with filters sheet (Dietary, Radius `1/3/5/10 km`, Max Effective Price, Min Verified Items, Open now), all 7 sort options, and coupon discount transparency (`Aai Mess`: ~~₹100~~ **₹80** with `NEAR20 −₹20`)
- `/messes/[id]` — Photo carousel, distance badge, ratings, Call/Directions/Save actions, About, metadata rows, applied vs rejected coupon explanations, and `View Today's Menu` CTA
- `/messes/[id]/menu` — Weekly day selector strip, steel thali hero photo, verified item count, Lunch/Dinner composition rows, and sticky `Join Mess` bar
- `/saved` — Saved favourite messes (persisted in `localStorage`)
- `/account` — Team handoff & portal tracker linked directly to GitHub issues

## Team Workflow

1. Read `AGENTS.md`, `GLOSSARY.md`, `CODING_STANDARDS.md`, and `docs/adr/` before picking up an issue.
2. Claim an unblocked issue on [GitHub Issues](https://github.com/Yashvin12/NearBite/issues) (`#2` first unlocks `#3` and `#5` in parallel).
3. Follow the `docs/adr/` seams — especially single `PricingEngine` (ADR-0002), mandatory `PendingChangeProposal` owner approval (ADR-0003), and verified DB rows only (ADR-0005).
