import Link from "next/link";
import {
  ArrowUpRight,
  ChartLineUp,
  Microphone,
  ShieldCheck,
  Storefront,
  UsersThree,
} from "@phosphor-icons/react/dist/ssr";
import { AuthStatusBar } from "@/components/AuthStatusBar";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";

const TEAM_TRACKS = [
  {
    title: "Backend Foundation & Auth/RBAC",
    issue: "#2",
    status: "Open for team",
    description:
      "FastAPI app, PostgreSQL/PostGIS schema, OTP + JWT auth, CLI seed script, and Docker Compose.",
    icon: ShieldCheck,
    url: "https://github.com/Yashvin12/NearBite/issues/2",
  },
  {
    title: "Customer Discovery Engine",
    issue: "#3",
    status: "Open for team",
    description:
      "Connect this frontend to live /api/discovery, backend PricingEngine, Leaflet radius map, and Redis cache.",
    icon: Storefront,
    url: "https://github.com/Yashvin12/NearBite/issues/3",
  },
  {
    title: "Orders, QR Visits & Reviews",
    issue: "#4",
    status: "Open for team",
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
    <div className="mx-auto w-full max-w-5xl px-4 pt-4 sm:px-6 lg:px-8">
      <header className="flex items-center justify-between gap-3 py-2">
        <Link href="/">
          <BrandLogo />
        </Link>
        <DesktopNav />
      </header>

      <main className="mt-5">
        <h1 className="font-serif text-3xl font-semibold text-ink-display">
          Portals &amp; Team Handoff
        </h1>
        <p className="mt-1.5 max-w-2xl text-sm text-ink-muted">
          The Customer Discovery frontend is live in preview mode. Remaining
          backend, owner AI, and regional admin tracks are open on GitHub for
          teammates to claim in parallel.
        </p>

        <div className="mt-5">
          <AuthStatusBar />
        </div>

        <div className="mt-6 grid gap-3 sm:grid-cols-2">
          {TEAM_TRACKS.map(({ title, issue, status, description, icon: Icon, url }) => (
            <a
              key={issue}
              href={url}
              target="_blank"
              rel="noreferrer"
              className="group flex flex-col justify-between rounded-2xl border border-border bg-surface p-5 shadow-warm-sm transition-all hover:border-terracotta-border hover:shadow-warm-md"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-terracotta-soft text-terracotta">
                    <Icon size={22} weight="duotone" aria-hidden="true" />
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-full bg-surface-warm px-2.5 py-1 font-mono text-[11px] font-bold text-ink-display">
                    {issue} · {status}
                  </span>
                </div>
                <h2 className="mt-3 text-base font-bold text-ink group-hover:text-terracotta">
                  {title}
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-ink-muted">
                  {description}
                </p>
              </div>
              <span className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-terracotta">
                View issue on GitHub
                <ArrowUpRight size={13} weight="bold" aria-hidden="true" />
              </span>
            </a>
          ))}
        </div>
      </main>
    </div>
  );
}
