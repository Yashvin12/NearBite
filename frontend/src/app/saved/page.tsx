"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Heart } from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { BrandLogo } from "@/components/BrandLogo";
import { MessCard } from "@/components/MessCard";
import { DesktopNav } from "@/components/Navigation";
import { useNearBite } from "@/components/NearBiteProvider";
import { fetchDiscovery } from "@/lib/api";
import type { RankedMess } from "@/types/nearbite";

export default function SavedPage() {
  const { token } = useAuth();
  const { savedIds, userCoords, locality } = useNearBite();
  const [allMesses, setAllMesses] = useState<RankedMess[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchDiscovery(
      {
        locality,
        lat: userCoords?.lat,
        lng: userCoords?.lng,
        maxDistanceKm: 50,
      },
      token,
    )
      .then((items) => {
        if (!cancelled) setAllMesses(items);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load saved messes.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [locality, userCoords, token]);

  const savedMesses = allMesses.filter((m) => savedIds.includes(m.id));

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

      <main className="mx-auto w-full max-w-6xl px-4 pb-8 pt-5 sm:px-6 lg:px-8">
        <h1 className="text-[24px] font-extrabold tracking-tight text-ink sm:text-[28px]">
          Saved Messes
        </h1>
        <p className="mt-1 text-sm text-ink-muted">
          Quickly compare daily menus and Coupon-adjusted Effective Prices for your favourites.
        </p>

        {loading ? (
          <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((i) => (
              <div
                key={i}
                className="overflow-hidden rounded-2xl border border-border bg-surface"
              >
                <div className="aspect-[16/10] w-full animate-pulse bg-surface-muted" />
                <div className="space-y-2 p-3.5">
                  <div className="h-4 w-2/3 animate-pulse rounded bg-surface-muted" />
                  <div className="h-3 w-1/2 animate-pulse rounded bg-surface-muted" />
                </div>
              </div>
            ))}
          </div>
        ) : error ? (
          <div className="mt-6 rounded-xl border border-brand-border bg-brand-soft p-4 text-sm font-medium text-ink">
            {error}
          </div>
        ) : savedMesses.length === 0 ? (
          <div className="mt-8 rounded-2xl border border-dashed border-border-strong bg-surface-subtle p-10 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-brand-soft text-brand">
              <Heart size={24} weight="duotone" aria-hidden="true" />
            </div>
            <p className="mt-3 text-base font-extrabold text-ink">No saved Messes yet</p>
            <p className="mt-1 text-sm text-ink-muted">
              Tap the heart icon on any Mess to keep it handy here.
            </p>
            <Link
              href="/search"
              className="mt-5 inline-flex min-h-[44px] items-center rounded-xl bg-brand px-5 text-sm font-bold text-white hover:bg-brand-dark"
            >
              Discover nearby Messes
            </Link>
          </div>
        ) : (
          <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {savedMesses.map((mess) => (
              <MessCard key={mess.id} mess={mess} />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
