import Link from "next/link";
import { ArrowUpRight, ChartLineUp } from "@phosphor-icons/react/dist/ssr";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";
import { PortalSummaryCard } from "@/components/PortalSummaryCard";

export default function AdminPortalPage() {
  return (
    <div className="mx-auto w-full max-w-5xl px-4 pt-4 sm:px-6 lg:px-8">
      <header className="flex items-center justify-between gap-3 py-2">
        <Link href="/">
          <BrandLogo />
        </Link>
        <DesktopNav />
      </header>

      <main className="mt-5 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-ink-display sm:text-3xl">
              Regional Admin Portal
            </h1>
            <p className="mt-1 text-sm text-ink-muted">
              Radius-scoped oversight summary for your assigned Region.
            </p>
          </div>
          <a
            href="https://github.com/Yashvin12/NearBite/issues/6"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 rounded-full border border-terracotta-border bg-terracotta-soft px-4 py-2 text-xs font-bold text-terracotta"
          >
            <ChartLineUp size={15} weight="fill" aria-hidden="true" />
            KPI Dashboard (#6)
            <ArrowUpRight size={13} weight="bold" aria-hidden="true" />
          </a>
        </div>

        <PortalSummaryCard role="admin" />
      </main>
    </div>
  );
}
