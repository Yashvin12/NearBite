import Link from "next/link";
import { ArrowLeft, ShieldCheck } from "@phosphor-icons/react/dist/ssr";
import { AuthForm } from "@/components/AuthForm";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";

export default function AuthPage() {
  return (
    <div className="min-h-[100dvh] bg-canvas">
      <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur-md">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-3 px-4 py-2 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <Link
              href="/account"
              aria-label="Back to account"
              className="inline-flex h-11 w-11 items-center justify-center rounded-full border border-border bg-surface text-ink hover:bg-surface-muted"
            >
              <ArrowLeft size={19} weight="bold" aria-hidden="true" />
            </Link>
            <BrandLogo compact />
          </div>
          <DesktopNav />
        </div>
      </header>

      <main className="mx-auto mt-6 w-full max-w-md px-4 pb-10">
        <div className="rounded-2xl border border-border bg-surface p-5 sm:p-6">
          <div className="flex items-center gap-2 text-brand">
            <ShieldCheck size={22} weight="fill" aria-hidden="true" />
            <h1 className="text-2xl font-extrabold tracking-tight text-ink">
              NearBite Account
            </h1>
          </div>
          <p className="mt-1 text-xs text-ink-muted">
            Role-based access for Customers and Mess Owners (Regional Admins are provisioned via CLI).
          </p>

          <AuthForm />
        </div>
      </main>
    </div>
  );
}
