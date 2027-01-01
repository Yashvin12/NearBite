"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  CaretDown,
  Crosshair,
  FadersHorizontal,
  List,
  MagnifyingGlass,
  MapPin,
  MapTrifold,
  Scales,
  Tag,
  UserCircle,
  X,
} from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { CompareDrawer } from "@/components/CompareDrawer";
import { MessCard } from "@/components/MessCard";
import { DesktopNav } from "@/components/Navigation";
import { useNearBite } from "@/components/NearBiteProvider";
import {
  fetchComparison,
  fetchDiscovery,
  fetchLocalities,
  getDefaultLocalityOptions,
} from "@/lib/api";
import type {
  DietaryPreference,
  LocalityOption,
  MealCategory,
  RankedMess,
  SortOption,
} from "@/types/nearbite";

const DiscoveryMap = dynamic(
  () => import("@/components/DiscoveryMap").then((mod) => mod.DiscoveryMap),
  {
    ssr: false,
    loading: () => (
      <div className="h-[380px] w-full animate-pulse rounded-2xl border border-border bg-surface-muted sm:h-[440px]" />
    ),
  },
);

const SORT_LABELS: Record<SortOption, string> = {
  nearest: "Nearest",
  lowest_final_price: "Lowest Effective Price",
  best_value: "Best Overall Value",
  highest_rated: "Highest Rated",
  most_ordered: "Most Ordered",
  most_visited: "Most Visited",
  currently_available: "Currently Available",
};

function SearchContent() {
  const searchParams = useSearchParams();
  const { token } = useAuth();
  const { locality, setLocality, userCoords, setUserCoords } = useNearBite();

  const initialQ = searchParams.get("q") ?? "";
  const initialCategory = (searchParams.get("category") as MealCategory) || "all";
  const initialDietary =
    (searchParams.get("dietary") as DietaryPreference | "all") || "all";
  const initialMaxPrice = searchParams.get("maxPrice")
    ? Number(searchParams.get("maxPrice"))
    : undefined;
  const initialMinItems = searchParams.get("minItems")
    ? Number(searchParams.get("minItems"))
    : undefined;
  const initialSort = (searchParams.get("sort") as SortOption) || "nearest";

  const [query, setQuery] = useState(initialQ);
  const [category] = useState<MealCategory>(initialCategory);
  const [dietary, setDietary] = useState<DietaryPreference | "all">(initialDietary);
  const [openOnly, setOpenOnly] = useState(false);
  const [hasCouponOnly, setHasCouponOnly] = useState(false);
  const [maxDistanceKm, setMaxDistanceKm] = useState<number | undefined>(undefined);
  const [maxPrice, setMaxPrice] = useState<number | undefined>(initialMaxPrice);
  const [minItems, setMinItems] = useState<number | undefined>(initialMinItems);
  const [sortBy, setSortBy] = useState<SortOption>(initialSort);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [viewMode, setViewMode] = useState<"list" | "map">("list");

  const [localities, setLocalities] = useState<LocalityOption[]>(() =>
    getDefaultLocalityOptions(),
  );
  const [geoStatus, setGeoStatus] = useState<string | null>(null);

  const [results, setResults] = useState<RankedMess[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [compareOpen, setCompareOpen] = useState(false);
  const [comparedMesses, setComparedMesses] = useState<RankedMess[]>([]);
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareError, setCompareError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchLocalities()
      .then((items) => {
        if (!cancelled && items.length > 0) setLocalities(items);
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
        q: query,
        category,
        dietary,
        openOnly,
        maxDistanceKm,
        maxPrice,
        minItems,
        sortBy,
      },
      token,
    )
      .then((items) => {
        if (!cancelled) setResults(items);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load discovery results.");
          setResults([]);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [
    locality,
    userCoords,
    query,
    category,
    dietary,
    openOnly,
    maxDistanceKm,
    maxPrice,
    minItems,
    sortBy,
    token,
    reloadTick,
  ]);

  const visibleResults = useMemo(() => {
    if (!hasCouponOnly) return results;
    return results.filter(
      (m) => m.pricing.discountAmount > 0 && m.pricing.appliedCoupon !== null,
    );
  }, [results, hasCouponOnly]);

  const mapCenter = useMemo(() => {
    if (userCoords) return userCoords;
    const match = localities.find(
      (loc) => loc.name.toLowerCase() === locality.toLowerCase(),
    );
    const fallback = getDefaultLocalityOptions()[0];
    return match ? { lat: match.lat, lng: match.lng } : { lat: fallback.lat, lng: fallback.lng };
  }, [userCoords, localities, locality]);

  const activeFilterCount = [
    dietary !== "all",
    openOnly,
    hasCouponOnly,
    maxDistanceKm !== undefined,
    maxPrice !== undefined,
    minItems !== undefined,
  ].filter(Boolean).length;

  function clearFilters() {
    setDietary("all");
    setOpenOnly(false);
    setHasCouponOnly(false);
    setMaxDistanceKm(undefined);
    setMaxPrice(undefined);
    setMinItems(undefined);
    setQuery("");
  }

  function handleLocateMe() {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setGeoStatus("Geolocation unavailable — choose a locality below.");
      return;
    }
    setGeoStatus("Locating...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setUserCoords({ lat: pos.coords.latitude, lng: pos.coords.longitude });
        setGeoStatus("Using your current location");
      },
      () => {
        setGeoStatus("Location permission denied — using manual locality.");
      },
      { timeout: 8000 },
    );
  }

  const toggleCompare = useCallback((id: string) => {
    setCompareIds((prev) => {
      if (prev.includes(id)) return prev.filter((item) => item !== id);
      if (prev.length >= 4) return prev;
      return [...prev, id];
    });
  }, []);

  useEffect(() => {
    if (!compareOpen) return;
    let cancelled = false;
    setCompareLoading(true);
    setCompareError(null);
    fetchComparison(compareIds, mapCenter, token)
      .then((items) => {
        if (!cancelled) setComparedMesses(items);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setCompareError(
            err instanceof Error ? err.message : "Could not load comparison.",
          );
        }
      })
      .finally(() => {
        if (!cancelled) setCompareLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [compareOpen, compareIds, mapCenter, token]);

  const chipClass = (active: boolean) =>
    `inline-flex min-h-[40px] shrink-0 items-center gap-1.5 rounded-lg border px-3 text-[12px] font-bold whitespace-nowrap transition-colors ${
      active
        ? "border-brand-border bg-brand-soft text-brand"
        : "border-border bg-surface text-ink hover:border-border-strong hover:bg-surface-subtle"
    }`;

  return (
    <div className="min-h-[100dvh] bg-canvas pb-20">
      {/* Sticky Discovery Header + Search + Quick Filters */}
      <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur-md">
        <div className="mx-auto w-full max-w-6xl px-4 pb-2.5 pt-2 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-2.5">
              <Link
                href="/"
                aria-label="Back to home"
                className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-border bg-surface text-ink transition-colors hover:bg-surface-muted"
              >
                <ArrowLeft size={19} weight="bold" aria-hidden="true" />
              </Link>
              <div className="min-w-0">
                <h1 className="truncate text-[17px] font-extrabold tracking-tight text-ink sm:text-[20px]">
                  Messes near {userCoords ? "you" : locality}
                </h1>
                {geoStatus && (
                  <p className="truncate text-[11px] font-medium text-ink-muted">
                    {geoStatus}
                  </p>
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

          {/* Search + Geolocation Row */}
          <div className="mt-2.5 flex flex-col gap-2 sm:flex-row sm:items-center">
            <div className="flex h-11 flex-1 items-center gap-2 rounded-xl border border-border bg-surface-subtle px-3 transition-colors focus-within:border-brand focus-within:bg-surface">
              <label htmlFor="search-input" className="sr-only">
                Search messes or dishes
              </label>
              <MagnifyingGlass size={18} weight="bold" className="shrink-0 text-brand" aria-hidden="true" />
              <input
                id="search-input"
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search thali, dal, paneer, mess..."
                className="w-full min-w-0 bg-transparent text-[14px] font-medium text-ink placeholder:text-ink-subtle focus:outline-none"
              />
              {query && (
                <button
                  type="button"
                  onClick={() => setQuery("")}
                  aria-label="Clear search"
                  className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-ink-muted hover:bg-surface-muted hover:text-ink"
                >
                  <X size={15} weight="bold" aria-hidden="true" />
                </button>
              )}
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleLocateMe}
                className="inline-flex h-11 shrink-0 items-center gap-1.5 rounded-xl border border-border bg-surface px-3 text-xs font-bold text-ink transition-colors hover:border-brand-border hover:text-brand"
              >
                <Crosshair size={15} weight="bold" aria-hidden="true" />
                <span>GPS</span>
              </button>

              <label className="sr-only" htmlFor="locality-select">
                Manual locality
              </label>
              <select
                id="locality-select"
                value={userCoords ? "__geo__" : locality}
                onChange={(e) => {
                  if (e.target.value !== "__geo__") {
                    setLocality(e.target.value);
                    setGeoStatus(null);
                  }
                }}
                className="h-11 min-w-[116px] flex-1 rounded-xl border border-border bg-surface px-3 text-xs font-bold text-ink focus:border-brand focus:outline-none sm:flex-none"
              >
                {userCoords && <option value="__geo__">GPS Location</option>}
                {localities.map((loc) => (
                  <option key={loc.name} value={loc.name}>
                    {loc.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Horizontal Quick-Filter Chips */}
          <div className="no-scrollbar -mx-4 mt-2.5 flex items-center gap-2 overflow-x-auto px-4 pb-0.5 sm:mx-0 sm:px-0">
            <button
              type="button"
              onClick={() => setFiltersOpen(true)}
              className={chipClass(activeFilterCount > 0)}
            >
              <FadersHorizontal size={15} weight="bold" aria-hidden="true" />
              <span>Filters{activeFilterCount > 0 ? ` (${activeFilterCount})` : ""}</span>
            </button>

            <label className={`relative ${chipClass(sortBy !== "nearest")}`}>
              <select
                aria-label="Sort messes"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as SortOption)}
                className="cursor-pointer appearance-none bg-transparent pr-4 font-bold focus:outline-none"
              >
                {(Object.keys(SORT_LABELS) as SortOption[]).map((key) => (
                  <option key={key} value={key}>
                    Sort: {SORT_LABELS[key]}
                  </option>
                ))}
              </select>
              <CaretDown
                size={13}
                weight="bold"
                className="pointer-events-none absolute right-2.5 text-ink-muted"
                aria-hidden="true"
              />
            </label>

            <button
              type="button"
              onClick={() => setOpenOnly((v) => !v)}
              aria-pressed={openOnly}
              className={chipClass(openOnly)}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  openOnly ? "bg-veg" : "bg-ink-subtle"
                }`}
              />
              <span>Open Now</span>
            </button>

            <button
              type="button"
              onClick={() => setDietary((d) => (d === "veg" ? "all" : "veg"))}
              aria-pressed={dietary === "veg"}
              className={chipClass(dietary === "veg")}
            >
              <span>Veg</span>
            </button>

            <button
              type="button"
              onClick={() => setMaxPrice((v) => (v === 90 ? undefined : 90))}
              aria-pressed={maxPrice === 90}
              className={`${chipClass(maxPrice === 90)} tabular-nums`}
            >
              <span>≤ ₹90</span>
            </button>

            <button
              type="button"
              onClick={() => setMinItems((v) => (v === 5 ? undefined : 5))}
              aria-pressed={minItems === 5}
              className={`${chipClass(minItems === 5)} tabular-nums`}
            >
              <span>5+ items</span>
            </button>

            <button
              type="button"
              onClick={() => setMaxDistanceKm((v) => (v === 1 ? undefined : 1))}
              aria-pressed={maxDistanceKm === 1}
              className={`${chipClass(maxDistanceKm === 1)} tabular-nums`}
            >
              <MapPin size={13} weight="fill" aria-hidden="true" />
              <span>Within 1 km</span>
            </button>

            <button
              type="button"
              onClick={() =>
                setSortBy((s) => (s === "best_value" ? "nearest" : "best_value"))
              }
              aria-pressed={sortBy === "best_value"}
              className={chipClass(sortBy === "best_value")}
            >
              <span>Best Value</span>
            </button>

            <button
              type="button"
              onClick={() => setHasCouponOnly((v) => !v)}
              aria-pressed={hasCouponOnly}
              className={chipClass(hasCouponOnly)}
            >
              <Tag size={13} weight="fill" aria-hidden="true" />
              <span>Has Coupon</span>
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl px-4 pt-3.5 sm:px-6 lg:px-8">
        {/* Results Count + List/Map Toggle */}
        <div className="flex items-center justify-between gap-2">
          <p className="text-[13px] font-semibold text-ink-muted tabular-nums">
            {loading
              ? "Searching nearby messes..."
              : `${visibleResults.length} ${visibleResults.length === 1 ? "Mess" : "Messes"} found`}
          </p>

          <div
            role="group"
            aria-label="Result view mode"
            className="inline-flex rounded-lg border border-border bg-surface-subtle p-0.5"
          >
            <button
              type="button"
              onClick={() => setViewMode("list")}
              aria-pressed={viewMode === "list"}
              className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-md px-3 text-xs font-bold transition-colors ${
                viewMode === "list"
                  ? "bg-ink text-white"
                  : "text-ink-muted hover:text-ink"
              }`}
            >
              <List size={14} weight="bold" aria-hidden="true" />
              List
            </button>
            <button
              type="button"
              onClick={() => setViewMode("map")}
              aria-pressed={viewMode === "map"}
              className={`inline-flex min-h-[36px] items-center gap-1.5 rounded-md px-3 text-xs font-bold transition-colors ${
                viewMode === "map"
                  ? "bg-ink text-white"
                  : "text-ink-muted hover:text-ink"
              }`}
            >
              <MapTrifold size={14} weight="bold" aria-hidden="true" />
              Map
            </button>
          </div>
        </div>

        {/* Results Grid / Map */}
        {loading ? (
          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4].map((i) => (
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
          <div className="mt-6 rounded-2xl border border-brand-border bg-brand-soft p-6 text-center">
            <p className="text-base font-extrabold text-ink">Unable to load messes</p>
            <p className="mt-1 text-sm text-ink-muted">{error}</p>
            <button
              type="button"
              onClick={() => setReloadTick((n) => n + 1)}
              className="mt-4 inline-flex min-h-[44px] items-center rounded-xl bg-brand px-5 text-sm font-bold text-white hover:bg-brand-dark"
            >
              Try again
            </button>
          </div>
        ) : viewMode === "map" ? (
          <div className="mt-3.5 space-y-4">
            <DiscoveryMap
              center={mapCenter}
              radiusKm={maxDistanceKm}
              messes={visibleResults}
              selectedIds={compareIds}
            />
            {visibleResults.length > 0 && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {visibleResults.map((mess) => (
                  <MessCard
                    key={mess.id}
                    mess={mess}
                    isCompared={compareIds.includes(mess.id)}
                    onToggleCompare={toggleCompare}
                  />
                ))}
              </div>
            )}
          </div>
        ) : visibleResults.length === 0 ? (
          <div className="mt-6 rounded-2xl border border-dashed border-border-strong bg-surface-subtle p-8 text-center">
            <p className="text-base font-extrabold text-ink">No messes match those filters</p>
            <p className="mt-1 text-sm text-ink-muted">
              Try raising your max budget, expanding the radius, or clearing filters.
            </p>
            <button
              type="button"
              onClick={clearFilters}
              className="mt-4 inline-flex min-h-[44px] items-center rounded-xl bg-brand px-5 text-sm font-bold text-white hover:bg-brand-dark"
            >
              Reset filters
            </button>
          </div>
        ) : (
          <div className="mt-3.5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {visibleResults.map((mess) => (
              <MessCard
                key={mess.id}
                mess={mess}
                isCompared={compareIds.includes(mess.id)}
                onToggleCompare={toggleCompare}
              />
            ))}
          </div>
        )}
      </main>

      {/* Floating Compare Bar (coordinated safely above BottomNav) */}
      {compareIds.length > 0 && (
        <div
          data-sticky-bar="compare"
          className="fixed inset-x-3 bottom-[calc(var(--bottom-nav-offset)+0.5rem)] z-30 mx-auto flex max-w-md items-center justify-between gap-2 rounded-xl bg-ink px-3.5 py-2 text-white shadow-warm-md md:bottom-6"
        >
          <div className="flex min-w-0 items-center gap-2 text-xs font-bold tabular-nums">
            <Scales size={17} weight="fill" className="shrink-0 text-white" aria-hidden="true" />
            <span className="truncate">{compareIds.length} selected</span>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              onClick={() => setCompareIds([])}
              className="min-h-[40px] rounded-lg px-2.5 text-xs font-semibold text-white/80 hover:text-white"
            >
              Clear
            </button>
            <button
              type="button"
              onClick={() => setCompareOpen(true)}
              className="min-h-[40px] rounded-lg bg-brand px-3.5 text-xs font-bold text-white hover:bg-brand-dark"
            >
              Compare prices
            </button>
          </div>
        </div>
      )}

      <CompareDrawer
        open={compareOpen}
        onClose={() => setCompareOpen(false)}
        messes={comparedMesses}
        onRemove={toggleCompare}
        onClear={() => {
          setCompareIds([]);
          setCompareOpen(false);
        }}
        loading={compareLoading}
        error={compareError}
      />

      {/* Filter Sheet Modal (dvh-safe + keyboard-safe scrolling) */}
      {filtersOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Filter messes"
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 backdrop-blur-[2px] md:items-center md:p-4"
        >
          <div className="flex max-h-[90dvh] w-full max-w-md flex-col overflow-hidden rounded-t-2xl border border-border bg-surface shadow-warm-md md:rounded-2xl">
            <div className="flex shrink-0 items-center justify-between border-b border-border px-5 py-3.5">
              <h2 className="text-[17px] font-extrabold text-ink">Smart Thali Filters</h2>
              <button
                type="button"
                onClick={() => setFiltersOpen(false)}
                aria-label="Close filters"
                className="flex h-11 w-11 items-center justify-center rounded-full bg-surface-muted text-ink hover:bg-border"
              >
                <X size={18} weight="bold" aria-hidden="true" />
              </button>
            </div>

            <div className="flex-1 space-y-5 overflow-y-auto px-5 py-4">
              <div>
                <p className="text-xs font-bold uppercase tracking-wide text-ink-muted">
                  Dietary Preference
                </p>
                <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {(["all", "veg", "non-veg", "jain"] as const).map((opt) => (
                    <button
                      key={opt}
                      type="button"
                      onClick={() => setDietary(opt)}
                      className={`min-h-[44px] rounded-xl border px-2 text-xs font-bold capitalize transition-colors ${
                        dietary === opt
                          ? "border-brand-border bg-brand-soft text-brand"
                          : "border-border bg-surface-subtle text-ink"
                      }`}
                    >
                      {opt}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <p className="text-xs font-bold uppercase tracking-wide text-ink-muted">
                  Distance Radius
                </p>
                <div className="mt-2 grid grid-cols-3 gap-2 sm:grid-cols-5">
                  {[undefined, 1, 3, 5, 10].map((km) => (
                    <button
                      key={String(km)}
                      type="button"
                      onClick={() => setMaxDistanceKm(km)}
                      className={`min-h-[44px] rounded-xl border px-2 text-xs font-bold tabular-nums transition-colors ${
                        maxDistanceKm === km
                          ? "border-brand-border bg-brand-soft text-brand"
                          : "border-border bg-surface-subtle text-ink"
                      }`}
                    >
                      {km === undefined ? "Any" : `${km} km`}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="budget-range"
                    className="text-xs font-bold uppercase tracking-wide text-ink-muted"
                  >
                    Max Effective Price (after Coupon)
                  </label>
                  <span className="text-sm font-extrabold text-brand tabular-nums">
                    {maxPrice ? `≤ ₹${maxPrice}` : "Any"}
                  </span>
                </div>
                <input
                  id="budget-range"
                  type="range"
                  min={50}
                  max={150}
                  step={5}
                  value={maxPrice ?? 150}
                  onChange={(e) => {
                    const val = Number(e.target.value);
                    setMaxPrice(val === 150 ? undefined : val);
                  }}
                  className="mt-3 h-2 w-full accent-brand"
                />
              </div>

              <div>
                <p className="text-xs font-bold uppercase tracking-wide text-ink-muted">
                  Minimum Verified Menu Items
                </p>
                <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {[undefined, 4, 5, 6].map((cnt) => (
                    <button
                      key={String(cnt)}
                      type="button"
                      onClick={() => setMinItems(cnt)}
                      className={`min-h-[44px] rounded-xl border px-2 text-xs font-bold tabular-nums transition-colors ${
                        minItems === cnt
                          ? "border-brand-border bg-brand-soft text-brand"
                          : "border-border bg-surface-subtle text-ink"
                      }`}
                    >
                      {cnt === undefined ? "Any" : `${cnt}+ items`}
                    </button>
                  ))}
                </div>
              </div>

              <label className="flex min-h-[44px] cursor-pointer items-center justify-between rounded-xl border border-border bg-surface-subtle px-3.5 py-2">
                <span className="text-xs font-bold text-ink">Only Messes with active Coupons</span>
                <input
                  type="checkbox"
                  checked={hasCouponOnly}
                  onChange={(e) => setHasCouponOnly(e.target.checked)}
                  className="h-4 w-4 accent-brand"
                />
              </label>
            </div>

            <div className="flex shrink-0 gap-2.5 border-t border-border bg-surface px-5 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3">
              <button
                type="button"
                onClick={clearFilters}
                className="min-h-[48px] flex-1 rounded-xl border border-border text-sm font-bold text-ink hover:bg-surface-muted"
              >
                Reset
              </button>
              <button
                type="button"
                onClick={() => setFiltersOpen(false)}
                className="min-h-[48px] flex-1 rounded-xl bg-brand text-sm font-bold text-white hover:bg-brand-dark"
              >
                Show {visibleResults.length} messes
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-6xl px-4 pt-6 sm:px-6 lg:px-8">
          <div className="h-11 w-56 animate-pulse rounded-xl bg-surface-muted" />
          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-56 animate-pulse rounded-2xl bg-surface-muted" />
            ))}
          </div>
        </div>
      }
    >
      <SearchContent />
    </Suspense>
  );
}
