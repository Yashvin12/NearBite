import Link from "next/link";
import { ArrowUpRight, Microphone } from "@phosphor-icons/react/dist/ssr";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";
import { PortalSummaryCard } from "@/components/PortalSummaryCard";

export default function OwnerPortalPage() {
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
              Mess Owner Portal
            </h1>
            <p className="mt-1 text-sm text-ink-muted">
              Role-scoped summary from verified relational records.
            </p>
          </div>
          <a
            href="https://github.com/Yashvin12/NearBite/issues/5"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 rounded-full border border-terracotta-border bg-terracotta-soft px-4 py-2 text-xs font-bold text-terracotta"
          >
            <Microphone size={15} weight="fill" aria-hidden="true" />
            AI Assistant (#5)
            <ArrowUpRight size={13} weight="bold" aria-hidden="true" />
          </a>
        </div>

        <PortalSummaryCard role="owner" />
      </main>
    </div>
  );
}
