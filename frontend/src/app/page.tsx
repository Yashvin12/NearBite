"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  CaretDown,
  CaretRight,
  MagnifyingGlass,
  MapPin,
  Sparkle,
  Storefront,
  UserCircle,
} from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { BrandLogo } from "@/components/BrandLogo";
import { DesktopNav } from "@/components/Navigation";
import { useNearBite } from "@/components/NearBiteProvider";
import { PopularMessCard } from "@/components/PopularMessCard";
import {
  fetchDiscovery,
  fetchLocalities,
  getDefaultLocalityOptions,
  isPreviewMode,
} from "@/lib/api";
import type { LocalityOption, MealCategory, RankedMess } from "@/types/nearbite";

const CATEGORY_TILES: {
  key: MealCategory;
  label: string;
  image: string;
  alt: string;
}[] = [
  {
    key: "all",
    label: "All",
    image: "/images/thali-hero.jpg",
    alt: "Assorted daily thalis",
  },
  {
    key: "veg",
    label: "Veg",
    image: "/images/thali-combo.jpg",
    alt: "Vegetarian thali meal",
  },
  {
    key: "non-veg",
    label: "Non-Veg",
    image: "/images/mess-hall.jpg",
    alt: "Non-vegetarian mess meal",
  },
  {
    key: "jain",
    label: "Jain",
    image: "/images/thali-hero.jpg",
    alt: "Jain vegetarian thali",
  },
  {
    key: "tiffin",
    label: "Tiffin",
    image: "/images/thali-combo.jpg",
    alt: "Daily tiffin box meal",
  },
  {
    key: "student-mess",
    label: "Student Mess",
    image: "/images/mess-hall.jpg",
    alt: "Student mess dining hall",
  },
];

export default function HomePage() {
  const router = useRouter();
  const { token } = useAuth();
  const { locality, setLocality, userCoords } = useNearBite();
  const [searchInput, setSearchInput] = useState("");
  const [activeCategory, setActiveCategory] = useState<MealCategory>("all");
  const [localityOpen, setLocalityOpen] = useState(false);

  const [localities, setLocalities] = useState<LocalityOption[]>(() =>
    getDefaultLocalityOptions(),
  );
  const [nearbyMesses, setNearbyMesses] = useState<RankedMess[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchLocalities()
      .then((items) => {
        if (!cancelled && items.length > 0) {
          setLocalities(items);
        }
      })
      .catch((err: unknown) => {
        console.warn("Unable to load localities from API", err);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    fetchDiscovery(
      {
        locality,
        lat: userCoords?.lat,
        lng: userCoords?.lng,
        category: activeCategory,
        sortBy: "nearest",
      },
      token,
    )
      .then((items) => {
        if (!cancelled) {
          setNearbyMesses(items.slice(0, 6));
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load nearby messes.");
          setNearbyMesses([]);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [locality, userCoords, activeCategory, token]);

  function handleSearchSubmit(e: React.FormEvent) {
    e.preventDefault();
    const params = new URLSearchParams();
    if (searchInput.trim()) params.set("q", searchInput.trim());
    if (activeCategory !== "all") params.set("category", activeCategory);
    router.push(`/search${params.toString() ? `?${params.toString()}` : ""}`);
  }

  return (
    <div className="min-h-[100dvh] bg-canvas">
      {/* Compact Sticky Location Header */}
      <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur-md">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-3 px-4 py-2 sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <Link href="/" className="hidden shrink-0 md:inline-flex">
              <BrandLogo />
            </Link>

            <div className="relative min-w-0">
              <button
                type="button"
                onClick={() => setLocalityOpen((prev) => !prev)}
                aria-expanded={localityOpen}
                aria-label="Select locality"
                className="flex min-h-[44px] max-w-[230px] items-center gap-2 rounded-xl px-1.5 text-left transition-colors hover:bg-surface-muted md:border md:border-border md:bg-surface-subtle md:px-3"
              >
                <MapPin
                  size={20}
                  weight="fill"
                  className="shrink-0 text-brand"
                  aria-hidden="true"
                />
                <span className="min-w-0 leading-tight">
                  <span className="flex items-center gap-1 text-[15px] font-extrabold text-ink">
                    <span className="truncate">{userCoords ? "Near you" : locality}</span>
                    <CaretDown
                      size={13}
                      weight="bold"
                      className="shrink-0 text-ink-muted"
                      aria-hidden="true"
                    />
                  </span>
                  <span className="block truncate text-[11px] font-medium text-ink-muted md:hidden">
                    Nearby Messes · Compare Prices
                  </span>
                </span>
              </button>

              {localityOpen && (
                <div className="absolute left-0 top-12 z-40 w-48 rounded-xl border border-border bg-surface p-1.5 shadow-warm-md">
                  {localities.map((loc) => {
                    const selected = !userCoords && loc.name === locality;
                    return (
                      <button
                        key={loc.name}
                        type="button"
                        onClick={() => {
                          setLocality(loc.name);
                          setLocalityOpen(false);
                        }}
                        className={`flex min-h-[44px] w-full items-center justify-between rounded-lg px-3 text-left text-sm font-semibold transition-colors ${
                          selected
                            ? "bg-brand-soft text-brand"
                            : "text-ink hover:bg-surface-muted"
                        }`}
                      >
                        <span className="truncate">{loc.name}</span>
                        {selected && (
                          <MapPin size={14} weight="fill" aria-hidden="true" />
                        )}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <DesktopNav />
            <Link
              href="/account"
              aria-label="Account and team portals"
              className="inline-flex h-11 w-11 items-center justify-center rounded-full border border-border bg-surface text-ink transition-colors hover:bg-surface-muted md:hidden"
            >
              <UserCircle size={22} weight="regular" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl px-4 pb-8 pt-3 sm:px-6 lg:px-8">
        {/* Prominent Rounded Search Bar */}
        <form onSubmit={handleSearchSubmit}>
          <label htmlFor="home-search" className="sr-only">
            Search thali, dal, paneer, mess
          </label>
          <div className="flex h-12 items-center gap-2.5 rounded-xl border border-border bg-surface-subtle px-3.5 transition-colors focus-within:border-brand focus-within:bg-surface">
            <MagnifyingGlass
              size={20}
              weight="bold"
              className="shrink-0 text-brand"
              aria-hidden="true"
            />
            <input
              id="home-search"
              type="search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search thali, dal, paneer, mess..."
              className="w-full min-w-0 bg-transparent text-[14px] font-medium text-ink placeholder:text-ink-subtle focus:outline-none sm:text-[15px]"
            />
            <button
              type="submit"
              className="hidden min-h-[36px] shrink-0 rounded-lg bg-brand px-4 text-xs font-bold text-white transition-colors hover:bg-brand-dark sm:inline-flex sm:items-center"
            >
              Search
            </button>
          </div>
        </form>

        {/* Preview Notice (Subtle) */}
        {isPreviewMode() && (
          <p className="mt-2.5 flex items-center gap-1.5 text-[11px] font-medium text-ink-muted">
            <Storefront size={13} weight="fill" className="shrink-0 text-brand" aria-hidden="true" />
            <span>Preview data · Set NEXT_PUBLIC_API_URL for live FastAPI records</span>
          </p>
        )}

        {/* Visual Food-Category Rail */}
        <section aria-label="Meal categories" className="mt-4">
          <div className="no-scrollbar -mx-4 flex gap-3.5 overflow-x-auto px-4 pb-1 sm:mx-0 sm:gap-5 sm:px-0">
            {CATEGORY_TILES.map(({ key, label, image, alt }) => {
              const selected = activeCategory === key;
              return (
                <button
                  key={key}
                  type="button"
                  onClick={() => setActiveCategory(key)}
                  aria-pressed={selected}
                  className="group flex shrink-0 flex-col items-center gap-1.5 focus:outline-none"
                >
                  <span
                    className={`relative h-[62px] w-[62px] overflow-hidden rounded-full bg-surface-muted transition-all sm:h-[72px] sm:w-[72px] ${
                      selected
                        ? "ring-2 ring-brand ring-offset-2 ring-offset-canvas"
                        : "ring-1 ring-border group-hover:ring-border-strong"
                    }`}
                  >
                    <img
                      src={image}
                      alt={alt}
                      className="h-full w-full object-cover transition-transform duration-200 group-hover:scale-105"
                    />
                    {selected && (
                      <span
                        aria-hidden="true"
                        className="absolute inset-0 bg-brand/15"
                      />
                    )}
                  </span>
                  <span
                    className={`max-w-[76px] truncate text-center text-[12px] leading-tight ${
                      selected
                        ? "font-extrabold text-brand"
                        : "font-semibold text-ink-muted group-hover:text-ink"
                    }`}
                  >
                    {label}
                  </span>
                </button>
              );
            })}
          </div>
        </section>

        {/* Compact Smart Thali Discovery Strip */}
        <section className="mt-4">
          <Link
            href="/search?dietary=veg&maxPrice=90&minItems=5&sort=lowest_final_price"
            className="flex min-h-[56px] items-center justify-between gap-3 rounded-xl border border-brand-border bg-brand-soft px-3.5 py-2.5 transition-colors hover:bg-brand-soft/75"
          >
            <div className="flex min-w-0 items-center gap-2.5">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand text-white">
                <Sparkle size={16} weight="fill" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="truncate text-[13px] font-extrabold text-ink sm:text-[14px]">
                  Smart Thali: <span className="tabular-nums">Veg · ≤ ₹90 · 5+ items</span>
                </p>
                <p className="truncate text-[11px] font-medium text-ink-muted">
                  Ranks true Effective Price after backend-validated Coupons
                </p>
              </div>
            </div>
            <CaretRight
              size={18}
              weight="bold"
              className="shrink-0 text-brand"
              aria-hidden="true"
            />
          </Link>
        </section>

        {/* Subtle section divider */}
        <div className="my-5 h-2 -mx-4 bg-surface-subtle sm:mx-0 sm:h-px sm:bg-border" />

        {/* Photo-Forward Vertical Mess Feed */}
        <section>
          <div className="mb-3.5 flex items-baseline justify-between gap-2">
            <div>
              <h1 className="text-[20px] font-extrabold tracking-tight text-ink sm:text-[24px]">
                Messes near {userCoords ? "you" : locality}
              </h1>
              <p className="text-[12px] font-medium text-ink-muted">
                Compare Effective Price, verified Menu Items &amp; ratings
              </p>
            </div>
            <Link
              href="/search"
              className="inline-flex min-h-[44px] shrink-0 items-center gap-0.5 text-[13px] font-bold text-brand hover:text-brand-dark"
            >
              <span>See all</span>
              <CaretRight size={14} weight="bold" aria-hidden="true" />
            </Link>
          </div>

          {loading ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {[1, 2, 3, 4].map((idx) => (
                <div
                  key={idx}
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
            <div className="rounded-xl border border-brand-border bg-brand-soft p-4 text-sm font-medium text-ink">
              {error}
            </div>
          ) : nearbyMesses.length === 0 ? (
            <div className="rounded-xl border border-dashed border-border-strong bg-surface-subtle p-8 text-center">
              <p className="text-sm font-bold text-ink">No messes found for this category</p>
              <button
                type="button"
                onClick={() => setActiveCategory("all")}
                className="mt-3 inline-flex min-h-[44px] items-center rounded-lg bg-brand px-4 text-xs font-bold text-white hover:bg-brand-dark"
              >
                Show all messes
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {nearbyMesses.map((mess) => (
                <PopularMessCard key={mess.id} mess={mess} />
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
