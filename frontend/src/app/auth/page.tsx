import Link from "next/link";
import { ArrowLeft, ShieldCheck } from "@phosphor-icons/react/dist/ssr";
import { AuthForm } from "@/components/AuthForm";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";

export default function AuthPage() {
  return (
    <div className="mx-auto w-full max-w-5xl px-4 pt-4 sm:px-6 lg:px-8">
      <header className="flex items-center justify-between gap-3 py-2">
        <div className="flex items-center gap-3">
          <Link
            href="/account"
            aria-label="Back to account"
            className="inline-flex h-10 w-10 items-center justify-center rounded-full border border-border bg-surface text-ink shadow-warm-sm hover:border-border-strong"
          >
            <ArrowLeft size={19} weight="bold" aria-hidden="true" />
          </Link>
          <BrandLogo compact />
        </div>
        <DesktopNav />
      </header>

      <main className="mx-auto mt-6 max-w-md rounded-3xl border border-border bg-surface p-6 shadow-warm-md">
        <div className="flex items-center gap-2 text-terracotta">
          <ShieldCheck size={22} weight="fill" aria-hidden="true" />
          <h1 className="text-2xl font-bold tracking-tight text-ink-display">
            NearBite Account
          </h1>
        </div>
        <p className="mt-1 text-xs text-ink-muted">
          Role-based access for Customers and Mess Owners (Regional Admins are provisioned via CLI).
        </p>

        <AuthForm />
      </main>
    </div>
  );
}
