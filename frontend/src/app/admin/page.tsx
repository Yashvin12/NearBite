import Link from "next/link";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";
import { AdminPortalClient } from "@/components/admin/AdminPortalClient";

export default function AdminPortalPage() {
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

      <main className="mx-auto w-full max-w-6xl px-4 pb-12 pt-5 sm:px-6 lg:px-8">
        <AdminPortalClient />
      </main>
    </div>
  );
}
