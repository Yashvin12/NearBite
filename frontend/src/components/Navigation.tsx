"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Heart,
  House,
  MagnifyingGlass,
  Storefront,
  UserCircle,
} from "@phosphor-icons/react";
import { useNearBite } from "@/components/NearBiteProvider";

const MOBILE_NAV_ITEMS = [
  { href: "/", label: "Home", icon: House },
  { href: "/search", label: "Search", icon: MagnifyingGlass },
  { href: "/messes", label: "Messes", icon: Storefront },
  { href: "/saved", label: "Saved", icon: Heart },
  { href: "/account", label: "Account", icon: UserCircle },
] as const;

const DESKTOP_NAV_ITEMS = [
  { href: "/", label: "Home", icon: House },
  { href: "/search", label: "Search", icon: MagnifyingGlass },
  { href: "/messes", label: "Messes", icon: Storefront },
  { href: "/saved", label: "Saved", icon: Heart },
] as const;

export function BottomNav() {
  const pathname = usePathname();
  const { savedIds } = useNearBite();

  return (
    <nav
      aria-label="Primary mobile navigation"
      className="fixed inset-x-0 bottom-0 z-40 border-t border-border bg-surface/98 px-1 pb-[max(0.375rem,env(safe-area-inset-bottom))] pt-0 shadow-bar backdrop-blur-md md:hidden"
    >
      <div className="mx-auto grid max-w-md grid-cols-5">
        {MOBILE_NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const isActive =
            href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={`relative flex min-h-[52px] flex-col items-center justify-center gap-0.5 px-1 text-[11px] font-semibold whitespace-nowrap transition-colors ${
                isActive ? "text-brand" : "text-ink-muted hover:text-ink"
              }`}
            >
              {isActive && (
                <span
                  aria-hidden="true"
                  className="absolute inset-x-3 top-0 h-[2.5px] rounded-b-full bg-brand"
                />
              )}
              <span className="relative flex h-6 w-6 items-center justify-center">
                <Icon
                  size={22}
                  weight={isActive ? "fill" : "regular"}
                  aria-hidden="true"
                />
                {href === "/saved" && savedIds.length > 0 && (
                  <span className="absolute -right-2.5 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-brand px-1 text-[9px] font-bold text-white tabular-nums">
                    {savedIds.length}
                  </span>
                )}
              </span>
              <span className="leading-none">{label}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}

export function DesktopNav() {
  const pathname = usePathname();
  const { savedIds } = useNearBite();

  return (
    <div className="hidden items-center gap-1 md:flex">
      {DESKTOP_NAV_ITEMS.map(({ href, label, icon: Icon }) => {
        const isActive =
          href === "/" ? pathname === "/" : pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-lg px-3.5 text-sm font-semibold whitespace-nowrap transition-colors ${
              isActive
                ? "bg-brand-soft text-brand"
                : "text-ink-muted hover:bg-surface-muted hover:text-ink"
            }`}
          >
            <Icon
              size={18}
              weight={isActive ? "fill" : "regular"}
              aria-hidden="true"
            />
            <span>{label}</span>
            {href === "/saved" && savedIds.length > 0 && (
              <span className="ml-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-brand px-1.5 text-[11px] font-bold text-white tabular-nums">
                {savedIds.length}
              </span>
            )}
          </Link>
        );
      })}
      <Link
        href="/account"
        aria-label="Account and team portals"
        className={`ml-1 inline-flex h-11 w-11 items-center justify-center rounded-full border transition-colors ${
          pathname.startsWith("/account")
            ? "border-brand-border bg-brand-soft text-brand"
            : "border-border bg-surface text-ink hover:border-border-strong hover:bg-surface-muted"
        }`}
      >
        <UserCircle size={22} weight={pathname.startsWith("/account") ? "fill" : "regular"} aria-hidden="true" />
      </Link>
    </div>
  );
}
