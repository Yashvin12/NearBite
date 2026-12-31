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
    <div className="mx-auto w-full max-w-5xl px-4 pt-4 sm:px-6 lg:px-8">
      <header className="flex items-center justify-between gap-3 py-2">
        <Link href="/">
          <BrandLogo />
        </Link>
        <DesktopNav />
      </header>

      <main className="mt-5">
        <h1 className="font-serif text-3xl font-semibold text-ink-display">
          Saved messes
        </h1>
        <p className="mt-1 text-sm text-ink-muted">
          Quickly compare menus and coupon-adjusted prices for your favourites.
        </p>

        {loading ? (
          <div className="mt-5 grid gap-3 md:grid-cols-2">
            {[1, 2].map((i) => (
              <div key={i} className="h-32 animate-pulse rounded-2xl bg-surface-warm" />
            ))}
          </div>
        ) : error ? (
          <div className="mt-6 rounded-2xl border border-terracotta-border bg-terracotta-soft p-5 text-sm text-ink-display">
            {error}
          </div>
        ) : savedMesses.length === 0 ? (
          <div className="mt-8 rounded-3xl border border-dashed border-border-strong bg-surface p-10 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-terracotta-soft text-terracotta">
              <Heart size={24} weight="duotone" aria-hidden="true" />
            </div>
            <p className="mt-3 text-base font-bold text-ink">No saved messes yet</p>
            <p className="mt-1 text-sm text-ink-muted">
              Tap the heart icon on any mess to keep it handy here.
            </p>
            <Link
              href="/search"
              className="mt-5 inline-flex rounded-full bg-terracotta px-5 py-2.5 text-sm font-bold text-white shadow-cta hover:bg-terracotta-dark"
            >
              Discover nearby messes
            </Link>
          </div>
        ) : (
          <div className="mt-5 grid gap-3 md:grid-cols-2">
            {savedMesses.map((mess) => (
              <MessCard key={mess.id} mess={mess} />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
