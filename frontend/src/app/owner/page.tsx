import Link from "next/link";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";
import { OwnerPortalClient } from "@/components/owner/OwnerPortalClient";

export default function OwnerPortalPage() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 pb-24 pt-4 sm:px-6 lg:px-8">
      <header className="flex items-center justify-between gap-3 py-2">
        <Link href="/">
          <BrandLogo />
        </Link>
        <DesktopNav />
      </header>

      <main className="mt-5 space-y-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-ink-display sm:text-3xl">
            Mess Owner Portal
          </h1>
          <p className="mt-1 text-sm text-ink-muted">
            Multilingual AI Command Assistant, mandatory Change Proposal approval, direct menu &amp; stock controls, and live analytics.
          </p>
        </div>

        <OwnerPortalClient />
      </main>
    </div>
  );
}
