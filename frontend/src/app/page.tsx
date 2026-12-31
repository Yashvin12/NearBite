"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  BowlFood,
  CaretDown,
  CaretRight,
  CookingPot,
  GraduationCap,
  House,
  Leaf,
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

const CATEGORY_CHIPS: {
  key: MealCategory;
  label: string;
  icon: typeof House;
}[] = [
  { key: "all", label: "All", icon: House },
  { key: "veg", label: "Veg", icon: Leaf },
  { key: "non-veg", label: "Non-Veg", icon: CookingPot },
  { key: "tiffin", label: "Tiffin", icon: BowlFood },
  { key: "student-mess", label: "Student Mess", icon: GraduationCap },
];

export default function HomePage() {
  const router = useRouter();
  const { token } = useAuth();
  const { locality, setLocality, userCoords } = useNearBite();
  const [searchInput, setSearchInput] = useState("");
  const [activeCategory, setActiveCategory] = useState<MealCategory>("all");
  const [bannerSlide, setBannerSlide] = useState(0);
  const [localityOpen, setLocalityOpen] = useState(false);

  const [localities, setLocalities] = useState<LocalityOption[]>(() =>
    getDefaultLocalityOptions(),
  );
  const [popularMesses, setPopularMesses] = useState<RankedMess[]>([]);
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
      .catch(() => {
        // Keep default locality coordinates if locality list cannot be fetched.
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
          setPopularMesses(items.slice(0, 4));
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not load nearby messes.");
          setPopularMesses([]);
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
    <div className="mx-auto w-full max-w-6xl px-4 pt-4 sm:px-6 lg:px-8">
      {/* Top App Header */}
      <header className="flex items-center justify-between gap-3 py-2">
        <Link href="/" className="shrink-0">
          <BrandLogo />
        </Link>

        <div className="flex items-center gap-2">
          <div className="relative">
            <button
              type="button"
              onClick={() => setLocalityOpen((prev) => !prev)}
              aria-expanded={localityOpen}
              aria-label="Select locality"
              className="inline-flex h-10 items-center gap-1.5 rounded-full border border-terracotta-border bg-terracotta-soft px-3 text-xs font-semibold text-ink-display transition-colors hover:bg-terracotta-border/60 sm:text-sm"
            >
              <MapPin size={15} weight="fill" className="text-terracotta" aria-hidden="true" />
              <span>{userCoords ? "Near you" : locality}</span>
              <CaretDown size={13} weight="bold" className="text-ink-muted" aria-hidden="true" />
            </button>
            {localityOpen && (
              <div className="absolute right-0 top-12 z-30 w-44 rounded-2xl border border-border bg-surface p-1.5 shadow-warm-md">
                {localities.map((loc) => (
                  <button
                    key={loc.name}
                    type="button"
                    onClick={() => {
                      setLocality(loc.name);
                      setLocalityOpen(false);
                    }}
                    className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-sm font-medium transition-colors ${
                      !userCoords && loc.name === locality
                        ? "bg-terracotta-soft text-terracotta"
                        : "text-ink hover:bg-surface-warm"
                    }`}
                  >
                    <span>{loc.name}</span>
                    {!userCoords && loc.name === locality && (
                      <MapPin size={13} weight="fill" aria-hidden="true" />
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>

          <DesktopNav />

          <Link
            href="/account"
            aria-label="Account and team portals"
            className="inline-flex h-10 w-10 items-center justify-center rounded-full border border-border bg-surface text-ink shadow-warm-sm transition-colors hover:border-border-strong md:hidden"
          >
            <UserCircle size={22} weight="regular" aria-hidden="true" />
          </Link>
        </div>
      </header>

      {/* Main Discovery Hero */}
      <main className="mt-5 grid gap-8 lg:grid-cols-12 lg:items-start lg:gap-10">
        <section className="lg:col-span-7">
          {isPreviewMode() && (
            <p className="mb-3 inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-3 py-1 text-[11px] font-semibold text-ink-muted">
              <Storefront size={13} weight="fill" className="text-terracotta" aria-hidden="true" />
              UI Preview · Set NEXT_PUBLIC_API_URL for live FastAPI data
            </p>
          )}

          <h1 className="font-serif text-[34px] font-semibold leading-[1.12] tracking-tight text-ink-display sm:text-5xl">
            Find tasty &amp; affordable messes near you
          </h1>

          {/* Search Bar */}
          <form onSubmit={handleSearchSubmit} className="mt-5">
            <label htmlFor="home-search" className="sr-only">
              Search mess, food or cuisine
            </label>
            <div className="flex items-center gap-2 rounded-2xl border border-border bg-surface px-4 py-3 shadow-warm-sm transition-all focus-within:border-terracotta/60 focus-within:ring-2 focus-within:ring-terracotta-soft">
              <MagnifyingGlass
                size={20}
                className="shrink-0 text-ink-muted"
                aria-hidden="true"
              />
              <input
                id="home-search"
                type="search"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search mess, food or cuisine"
                className="w-full bg-transparent text-[15px] text-ink placeholder:text-ink-subtle focus:outline-none"
              />
              <button
                type="submit"
                className="hidden shrink-0 rounded-xl bg-terracotta px-4 py-1.5 text-sm font-semibold text-white transition-colors hover:bg-terracotta-dark sm:inline-flex"
              >
                Search
              </button>
            </div>
          </form>

          {/* Category Icon Chips */}
          <div
            role="group"
            aria-label="Meal categories"
            className="no-scrollbar mt-5 flex gap-3 overflow-x-auto pb-1 sm:gap-4"
          >
            {CATEGORY_CHIPS.map(({ key, label, icon: Icon }) => {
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
                    className={`flex h-14 w-14 items-center justify-center rounded-2xl border transition-all sm:h-16 sm:w-16 ${
                      selected
                        ? "border-terracotta-border bg-terracotta-soft text-terracotta shadow-warm-sm"
                        : "border-border bg-surface text-terracotta/80 hover:border-border-strong hover:bg-surface-warm"
                    }`}
                  >
                    <Icon
                      size={26}
                      weight={selected ? "fill" : "duotone"}
                      aria-hidden="true"
                    />
                  </span>
                  <span
                    className={`max-w-[72px] text-center text-[11px] leading-tight sm:text-xs ${
                      selected
                        ? "font-bold text-ink-display"
                        : "font-medium text-ink-muted group-hover:text-ink"
                    }`}
                  >
                    {label}
                  </span>
                </button>
              );
            })}
          </div>

          {/* Smart Thali Quick Action */}
          <Link
            href="/search?dietary=veg&maxPrice=90&minItems=5&sort=lowest_final_price"
            className="mt-5 flex items-center justify-between gap-3 rounded-2xl border border-terracotta-border bg-terracotta-soft/80 px-4 py-3 transition-colors hover:bg-terracotta-soft"
          >
            <div className="flex items-center gap-3 min-w-0">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-terracotta text-white">
                <Sparkle size={18} weight="fill" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="text-sm font-bold text-ink-display">
                  Smart Thali: Veg · ≤ ₹90 · 5+ items
                </p>
                <p className="truncate text-xs text-ink-muted">
                  Compares final prices after valid coupons
                </p>
              </div>
            </div>
            <CaretRight size={18} weight="bold" className="shrink-0 text-terracotta" aria-hidden="true" />
          </Link>
        </section>

        {/* Featured Banner Card */}
        <section className="lg:col-span-5 lg:pt-2">
          <div className="relative overflow-hidden rounded-3xl border border-border bg-gradient-to-br from-[#F7EEE5] via-[#F4E7DA] to-[#EFE0D1] p-5 shadow-warm-sm sm:p-6">
            <div className="grid grid-cols-12 items-center gap-3">
              <div className="col-span-7">
                {bannerSlide === 0 ? (
                  <>
                    <h2 className="text-[20px] font-extrabold leading-tight tracking-tight text-ink-display sm:text-2xl">
                      Home-style meals near you
                    </h2>
                    <p className="mt-2 text-xs leading-relaxed text-ink-muted sm:text-sm">
                      Compare messes, daily menus, and coupon-adjusted prices.
                    </p>
                    <Link
                      href="/search"
                      className="mt-4 inline-flex items-center gap-1 rounded-full bg-terracotta px-4 py-2 text-xs font-bold text-white shadow-cta transition-colors hover:bg-terracotta-dark"
                    >
                      Explore messes
                      <CaretRight size={13} weight="bold" aria-hidden="true" />
                    </Link>
                  </>
                ) : (
                  <>
                    <h2 className="text-[20px] font-extrabold leading-tight tracking-tight text-ink-display sm:text-2xl">
                      Coupons cut your real thali cost
                    </h2>
                    <p className="mt-2 text-xs leading-relaxed text-ink-muted sm:text-sm">
                      A ₹100 thali with ₹20 off beats an ₹85 thali every day.
                    </p>
                    <Link
                      href="/search?sort=lowest_final_price"
                      className="mt-4 inline-flex items-center gap-1 rounded-full bg-terracotta px-4 py-2 text-xs font-bold text-white shadow-cta transition-colors hover:bg-terracotta-dark"
                    >
                      Compare prices
                      <CaretRight size={13} weight="bold" aria-hidden="true" />
                    </Link>
                  </>
                )}
              </div>

              <div className="col-span-5 flex justify-end">
                <div className="relative h-28 w-28 overflow-hidden rounded-full border-4 border-surface shadow-warm-md sm:h-36 sm:w-36">
                  <img
                    src={bannerSlide === 0 ? "/images/thali-hero.jpg" : "/images/thali-combo.jpg"}
                    alt="Home-style Indian vegetarian steel thali"
                    className="h-full w-full object-cover"
                  />
                </div>
              </div>
            </div>

            <div className="mt-4 flex items-center gap-1.5">
              {[0, 1].map((idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => setBannerSlide(idx)}
                  aria-label={`Show banner slide ${idx + 1}`}
                  className={`h-2 rounded-full transition-all ${
                    bannerSlide === idx
                      ? "w-5 bg-terracotta"
                      : "w-2 bg-terracotta/25 hover:bg-terracotta/50"
                  }`}
                />
              ))}
            </div>
          </div>
        </section>
      </main>

      {/* Popular Near You */}
      <section className="mt-8 pb-6">
        <div className="mb-3.5 flex items-center justify-between">
          <h2 className="text-[20px] font-bold tracking-tight text-ink sm:text-2xl">
            Popular near you
          </h2>
          <Link
            href="/search"
            className="inline-flex items-center gap-0.5 text-sm font-semibold text-terracotta hover:text-terracotta-dark"
          >
            See all
            <CaretRight size={15} weight="bold" aria-hidden="true" />
          </Link>
        </div>

        {loading ? (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 lg:gap-4">
            {[1, 2, 3, 4].map((idx) => (
              <div key={idx} className="h-48 animate-pulse rounded-2xl bg-surface-warm" />
            ))}
          </div>
        ) : error ? (
          <div className="rounded-2xl border border-terracotta-border bg-terracotta-soft p-5 text-sm text-ink-display">
            {error}
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 lg:gap-4">
            {popularMesses.map((mess) => (
              <PopularMessCard key={mess.id} mess={mess} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
