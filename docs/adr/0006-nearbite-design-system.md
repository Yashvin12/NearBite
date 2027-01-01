# NearBite Design System Alignment

Record of the revised discovery-first visual identity inspired by the layout density, crisp typography, color contrast, and thumb-friendly mobile ergonomics of Indian food discovery apps (Zomato / Swiggy) — strictly adapted for in-person **Mess** discovery and **Thali** price comparison (no cart, checkout bar, rider/delivery ETA copy, or upsell banners).

## Typography

- **Primary UI & Display Font**: `Plus Jakarta Sans` (weights `400`, `500`, `600`, `700`, `800`). `Lora` serif is removed completely across all routes.
- **Heading Scale & Weight**: Tight negative tracking (`-0.02em` to `-0.03em`) with strong weight contrast (`800` for page titles and `₹` **Effective Price**, `600–700` for card titles and metadata, `500` for secondary labels).
- **Numeric Discipline**: `tabular-nums` applied strictly to prices, distances, ratings, verified **Menu Item** counts, and KPI values.
- **Coupon Codes**: `JetBrains Mono` reserved strictly for **Coupon** codes (e.g., `SAVE20`).

## Color Tokens & Surfaces

- **Canvas & Cards**: Pure white `#FFFFFF` (`--color-canvas`, `--color-surface`) with subtle cool neutral strips `#F4F4F6` (`--color-surface-muted`) and `#F8F8FA` (`--color-surface-subtle`).
- **Hairlines**: Crisp 1px neutral borders `#E5E7EB` (`--color-border`) and `#D1D5DB` (`--color-border-strong`), replacing warm cream/beige surfaces and puffy warm shadows.
- **Ink**: High-contrast dark ink `#1C1C1C` (`--color-ink`, `--color-ink-display`) and WCAG AA muted ink `#5E626E` (`--color-ink-muted`) / `#6E7280` (`--color-ink-subtle`).
- **Brand Accent**: Crisp food-app crimson `#D22F3C` (`--color-brand`, hover `#B0222E`, soft tint `#FFF1F2`, border `#FECDD3`), maintaining WCAG AA contrast (`≥ 5.0:1`) for white text and active chip/coupon highlights.
- **Rating & Veg Green**: Solid signature green `#1F7A46` (`--color-veg`, soft `#EAF6EE`, `5.36:1` contrast with white text) for solid `4.3 ★` **Verified Review** badges and open/vegetarian indicators.
- **Amber**: `#D97706` (`--color-amber`, soft `#FEF3C7`) strictly for secondary highlights, Jain/warning markers, and chart accents.
- **Icons**: `@phosphor-icons/react` exclusively (no emoji UI icons).

## Elevation & Safe Areas

- Flat, photography-forward cards with clean `1px` hairline borders; subtle neutral elevation reserved for sticky headers, bottom navigation, floating compare bars, and bottom sheets.
- Root layout exports Next.js `Viewport` with `width: "device-width"`, `initialScale: 1`, and `viewportFit: "cover"`.
- Floating controls, sticky bars, and bottom sheets use `dvh`-safe heights (`max-h-[90dvh]`), internal scrolling, and `env(safe-area-inset-bottom)` coordinated via `--bottom-nav-offset`.
- **Chatbot Launcher Slot (`#12`)**: Anchor the floating Customer Chatbot launcher above `BottomNav` using `calc(var(--bottom-nav-offset) + 0.75rem)` on mobile, yielding upward when the `/search` compare bar or `/messes/[id]/menu` sticky CTA is visible.

## Navigation & Discovery Hierarchy

- **Mobile `BottomNav`**: Discovery-first 5-tab bar: `Home`, `Search`, `Messes`, `Saved`, and `Account` (guaranteeing consistent mobile access to `/account` and role portals across all inner routes). Secondary meal-plan records (**Orders**, **Subscriptions**, **QR Verified Visits**, **Complaints**) live inside `/account`, while `/orders` remains directly reachable and functional.
- **Desktop Top Nav**: Mirrors the discovery-first links (`Home`, `Search`, `Messes`, `Saved`) plus the `Account` button.
- **Mess Detail & Menu**: Lead with **Directions**, **Call**, **Save**, **Weekly Menu**, **Coupon** breakdown, **QR Verified Visit**, and 4-axis **Verified Reviews**. **Order / Subscribe** and **Join Mess** remain available as secondary actions without delivery/checkout framing.
