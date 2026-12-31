"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Heart,
  House,
  MagnifyingGlass,
  Receipt,
  Storefront,
  UserCircle,
} from "@phosphor-icons/react";
import { useNearBite } from "@/components/NearBiteProvider";

const MOBILE_NAV_ITEMS = [
  { href: "/", label: "Home", icon: House },
  { href: "/search", label: "Search", icon: MagnifyingGlass },
  { href: "/orders", label: "Orders", icon: Receipt },
  { href: "/saved", label: "Saved", icon: Heart },
] as const;

const DESKTOP_NAV_ITEMS = [
  { href: "/", label: "Home", icon: House },
  { href: "/search", label: "Search", icon: MagnifyingGlass },
  { href: "/messes", label: "Messes", icon: Storefront },
  { href: "/orders", label: "Orders", icon: Receipt },
  { href: "/saved", label: "Saved", icon: Heart },
] as const;

export function BottomNav() {
  const pathname = usePathname();
  const { savedIds } = useNearBite();

  return (
    <nav
      aria-label="Primary mobile navigation"
      className="fixed inset-x-0 bottom-0 z-40 border-t border-border bg-surface/95 px-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] pt-2 backdrop-blur-md md:hidden"
    >
      <div className="mx-auto grid max-w-md grid-cols-4 gap-1">
        {MOBILE_NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const isActive =
            href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={`relative flex flex-col items-center gap-0.5 rounded-2xl py-2 text-[11px] font-semibold transition-colors ${
                isActive
                  ? "bg-terracotta-soft text-terracotta"
                  : "text-ink-muted hover:text-ink"
              }`}
            >
              <div className="relative">
                <Icon
                  size={22}
                  weight={isActive ? "fill" : "regular"}
                  aria-hidden="true"
                />
                {href === "/saved" && savedIds.length > 0 && (
                  <span className="absolute -right-2 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-terracotta px-1 text-[9px] font-bold text-white tabular-nums">
                    {savedIds.length}
                  </span>
                )}
              </div>
              <span>{label}</span>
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
            className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-sm font-semibold whitespace-nowrap transition-colors ${
              isActive
                ? "bg-terracotta-soft text-terracotta"
                : "text-ink-muted hover:bg-surface-warm hover:text-ink"
            }`}
          >
            <Icon
              size={17}
              weight={isActive ? "fill" : "regular"}
              aria-hidden="true"
            />
            <span>{label}</span>
            {href === "/saved" && savedIds.length > 0 && (
              <span className="ml-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-terracotta px-1.5 text-[11px] font-bold text-white tabular-nums">
                {savedIds.length}
              </span>
            )}
          </Link>
        );
      })}
      <Link
        href="/account"
        aria-label="Account and team portals"
        className={`ml-1 inline-flex h-10 w-10 items-center justify-center rounded-full border transition-colors ${
          pathname.startsWith("/account")
            ? "border-terracotta-border bg-terracotta-soft text-terracotta"
            : "border-border bg-surface text-ink hover:border-border-strong"
        }`}
      >
        <UserCircle size={22} weight="regular" aria-hidden="true" />
      </Link>
    </div>
  );
}
