"use client";

import Link from "next/link";
import { ShieldCheck, SignIn, SignOut, UserCircle } from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { isPreviewMode } from "@/lib/api";

const ROLE_LABELS = {
  customer: "Customer",
  owner: "Mess Owner",
  admin: "Regional Admin",
} as const;

const PORTAL_LINKS = [
  { href: "/", label: "Customer Discovery" },
  { href: "/orders", label: "Orders & Activity" },
  { href: "/owner", label: "Mess Owner Portal" },
  { href: "/admin", label: "Regional Admin Portal" },
] as const;

export function AuthStatusBar() {
  const { user, isLoading, logout } = useAuth();
  const preview = isPreviewMode();

  if (isLoading) {
    return (
      <div className="h-24 animate-pulse rounded-2xl border border-border bg-surface" />
    );
  }

  return (
    <div className="space-y-3 rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {user ? (
          <>
            <div className="flex items-center gap-3 min-w-0">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-veg-soft text-veg">
                <ShieldCheck size={22} weight="fill" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="truncate text-sm font-bold text-ink">{user.full_name}</p>
                <p className="truncate text-xs text-ink-muted">
                  {user.email} ·{" "}
                  <span className="font-semibold text-veg">{ROLE_LABELS[user.role]}</span>
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={logout}
              className="inline-flex items-center gap-1.5 rounded-full border border-border px-4 py-2 text-xs font-semibold text-ink hover:bg-surface-warm"
            >
              <SignOut size={15} weight="bold" aria-hidden="true" />
              Sign out
            </button>
          </>
        ) : (
          <>
            <div className="flex items-center gap-3 min-w-0">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-terracotta-soft text-terracotta">
                <UserCircle size={22} weight="duotone" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="text-sm font-bold text-ink">
                  {preview ? "Preview Mode (Backend URL unset)" : "Not signed in"}
                </p>
                <p className="text-xs text-ink-muted">
                  {preview
                    ? "Set NEXT_PUBLIC_API_URL to enable OTP + JWT authentication."
                    : "Sign in or verify your email with OTP to access role portals."}
                </p>
              </div>
            </div>
            <Link
              href="/auth"
              className="inline-flex items-center gap-1.5 rounded-full bg-terracotta px-4 py-2 text-xs font-bold text-white shadow-cta hover:bg-terracotta-dark"
            >
              <SignIn size={15} weight="bold" aria-hidden="true" />
              Sign in / Register
            </Link>
          </>
        )}
      </div>

      <nav aria-label="Portal navigation" className="flex flex-wrap gap-2 border-t border-border pt-3">
        {PORTAL_LINKS.map((link) => (
          <Link
            key={link.href}
            href={link.href}
            className="inline-flex min-h-[40px] items-center rounded-lg border border-border bg-surface-subtle px-3 text-xs font-bold text-ink hover:border-brand-border hover:bg-brand-soft hover:text-brand"
          >
            {link.label}
          </Link>
        ))}
      </nav>
    </div>
  );
}
