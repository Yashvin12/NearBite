import Link from "next/link";
import {
  ArrowUpRight,
  CalendarBlank,
  ChartLineUp,
  Flag,
  Microphone,
  QrCode,
  Receipt,
  ShieldCheck,
  Storefront,
  UsersThree,
} from "@phosphor-icons/react/dist/ssr";
import { AuthStatusBar } from "@/components/AuthStatusBar";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";

const ACTIVITY_LINKS = [
  {
    href: "/orders",
    label: "Orders",
    description: "Server-validated meal receipts",
    icon: Receipt,
  },
  {
    href: "/orders?tab=subscriptions",
    label: "Subscriptions",
    description: "Weekly & monthly meal plans",
    icon: CalendarBlank,
  },
  {
    href: "/orders?tab=visits",
    label: "Verified Visits",
    description: "QR check-in history",
    icon: QrCode,
  },
  {
    href: "/orders?tab=complaints",
    label: "Complaints",
    description: "Track hygiene & pricing issues",
    icon: Flag,
  },
] as const;

const TEAM_TRACKS = [
  {
    title: "Backend Foundation & Auth/RBAC",
    issue: "#2",
    status: "Done",
    description:
      "FastAPI app, PostgreSQL/PostGIS schema, OTP + JWT auth, CLI seed script, and Docker Compose.",
    icon: ShieldCheck,
    url: "https://github.com/Yashvin12/NearBite/issues/2",
  },
  {
    title: "Customer Discovery Engine",
    issue: "#3",
    status: "Done",
    description:
      "Live /api/discovery, backend PricingEngine, Leaflet radius map, compare drawer, and Redis cache.",
    icon: Storefront,
    url: "https://github.com/Yashvin12/NearBite/issues/3",
  },
  {
    title: "Orders, QR Visits & Reviews",
    issue: "#4",
    status: "Implemented",
    description:
      "Server-validated orders, subscriptions, QR check-in verification, multi-axis reviews, and complaints.",
    icon: UsersThree,
    url: "https://github.com/Yashvin12/NearBite/issues/4",
  },
  {
    title: "Mess Owner AI Portal",
    issue: "#5",
    status: "Open for team",
    description:
      "Whisper voice, PaddleOCR uploads, multilingual intents, human-in-the-loop Change Proposals, and Recharts analytics.",
    icon: Microphone,
    url: "https://github.com/Yashvin12/NearBite/issues/5",
  },
  {
    title: "Regional Admin & Intelligence",
    issue: "#6 & #7",
    status: "Open for team",
    description:
      "20 km radius KPI dashboard, regional map, mess verification, Anomaly Alerts, NL search, and forecasting.",
    icon: ChartLineUp,
    url: "https://github.com/Yashvin12/NearBite/issues/6",
  },
];

export default function AccountPage() {
  return (
    <div className="min-h-[100dvh] bg-canvas">
      <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur-md">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-3 px-4 py-2 sm:px-6 lg:px-8">
          <Link href="/">
            <BrandLogo />
          </Link>
          <DesktopNav />
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl px-4 pb-10 pt-5 sm:px-6 lg:px-8">
        <h1 className="text-[24px] font-extrabold tracking-tight text-ink sm:text-[28px]">
          Account &amp; Portals
        </h1>
        <p className="mt-1 max-w-2xl text-sm text-ink-muted">
          Manage your profile, secondary meal-plan records, Mess Owner Portal, and Regional Admin dashboard.
        </p>

        <div className="mt-5">
          <AuthStatusBar />
        </div>

        {/* Secondary Customer Meal-Plan & Activity Records */}
        <section className="mt-6">
          <h2 className="text-[16px] font-extrabold text-ink">
            My Activity &amp; Meal Plans
          </h2>
          <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {ACTIVITY_LINKS.map(({ href, label, description, icon: Icon }) => (
              <Link
                key={href}
                href={href}
                className="flex min-h-[68px] items-center gap-3 rounded-xl border border-border bg-surface p-3.5 transition-colors hover:border-brand-border hover:bg-surface-subtle"
              >
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-soft text-brand">
                  <Icon size={20} weight="duotone" aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-extrabold text-ink">{label}</p>
                  <p className="truncate text-xs text-ink-muted">{description}</p>
                </div>
              </Link>
            ))}
          </div>
        </section>

        {/* Engineering Tracks */}
        <section className="mt-7">
          <h2 className="text-[16px] font-extrabold text-ink">
            Platform Tracks &amp; Handoff
          </h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {TEAM_TRACKS.map(({ title, issue, status, description, icon: Icon, url }) => (
              <a
                key={issue}
                href={url}
                target="_blank"
                rel="noreferrer"
                className="group flex flex-col justify-between rounded-2xl border border-border bg-surface p-4 transition-colors hover:border-brand-border"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-soft text-brand">
                      <Icon size={21} weight="duotone" aria-hidden="true" />
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-md bg-surface-muted px-2 py-1 font-mono text-[11px] font-bold text-ink">
                      {issue} · {status}
                    </span>
                  </div>
                  <h3 className="mt-3 text-base font-extrabold text-ink group-hover:text-brand">
                    {title}
                  </h3>
                  <p className="mt-1 text-xs leading-relaxed text-ink-muted">
                    {description}
                  </p>
                </div>
                <span className="mt-3.5 inline-flex items-center gap-1 text-xs font-bold text-brand">
                  View issue on GitHub
                  <ArrowUpRight size={13} weight="bold" aria-hidden="true" />
                </span>
              </a>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
