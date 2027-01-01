import Link from "next/link";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";
import { OwnerPortalClient } from "@/components/owner/OwnerPortalClient";

export default function OwnerPortalPage() {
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

      <main className="mx-auto w-full max-w-6xl space-y-5 px-4 pb-12 pt-5 sm:px-6 lg:px-8">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-ink sm:text-3xl">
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
