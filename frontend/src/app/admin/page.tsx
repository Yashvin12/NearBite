import Link from "next/link";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";
import { AdminPortalClient } from "@/components/admin/AdminPortalClient";

export default function AdminPortalPage() {
  return (
    <div className="mx-auto w-full max-w-6xl px-4 pt-4 sm:px-6 lg:px-8">
      <header className="flex items-center justify-between gap-3 py-2">
        <Link href="/">
          <BrandLogo />
        </Link>
        <DesktopNav />
      </header>

      <main className="mt-5">
        <AdminPortalClient />
      </main>
    </div>
  );
}
