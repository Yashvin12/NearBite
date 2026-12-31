"use client";

import Link from "next/link";
import { Suspense, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  CaretDown,
  FadersHorizontal,
  MagnifyingGlass,
  MapPin,
  X,
} from "@phosphor-icons/react";
import { MessCard } from "@/components/MessCard";
import { DesktopNav } from "@/components/Navigation";
import { useNearBite } from "@/components/NearBiteProvider";
import { queryPreviewMesses } from "@/lib/api";
import type { DietaryPreference, MealCategory, SortOption } from "@/types/nearbite";

const SORT_LABELS: Record<SortOption, string> = {
  nearest: "Nearest",
  lowest_final_price: "Lowest final price",
  best_value: "Best overall value",
  highest_rated: "Highest rated",
  most_ordered: "Most ordered",
  most_visited: "Most visited",
  currently_available: "Currently available",
};

function SearchContent() {
  const searchParams = useSearchParams();
  const { locality } = useNearBite();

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
  const [maxDistanceKm, setMaxDistanceKm] = useState<number | undefined>(undefined);
  const [maxPrice, setMaxPrice] = useState<number | undefined>(initialMaxPrice);
  const [minItems, setMinItems] = useState<number | undefined>(initialMinItems);
  const [sortBy, setSortBy] = useState<SortOption>(initialSort);
  const [filtersOpen, setFiltersOpen] = useState(false);

  const results = useMemo(
    () =>
      queryPreviewMesses({
        locality,
        q: query,
        category,
        dietary,
        openOnly,
        maxDistanceKm,
        maxPrice,
        minItems,
        sortBy,
      }),
    [locality, query, category, dietary, openOnly, maxDistanceKm, maxPrice, minItems, sortBy],
  );

  const activeFilterCount = [
    dietary !== "all",
    openOnly,
    maxDistanceKm !== undefined,
    maxPrice !== undefined,
    minItems !== undefined,
  ].filter(Boolean).length;

  function clearFilters() {
    setDietary("all");
    setOpenOnly(false);
    setMaxDistanceKm(undefined);
    setMaxPrice(undefined);
    setMinItems(undefined);
    setQuery("");
  }

  return (
    <div className="mx-auto w-full max-w-5xl px-4 pt-4 sm:px-6 lg:px-8">
      {/* Header */}
      <header className="flex items-center justify-between gap-3 py-2">
        <div className="flex items-center gap-3 min-w-0">
          <Link
            href="/"
            aria-label="Back to home"
            className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-border bg-surface text-ink shadow-warm-sm hover:border-border-strong"
          >
            <ArrowLeft size={19} weight="bold" aria-hidden="true" />
          </Link>
          <h1 className="truncate text-[20px] font-bold tracking-tight text-ink sm:text-2xl">
            Messes near {locality}
          </h1>
        </div>
        <DesktopNav />
      </header>

      {/* Search Box */}
      <div className="mt-3">
        <label htmlFor="search-input" className="sr-only">
          Search messes or dishes
        </label>
        <div className="flex items-center gap-2 rounded-2xl border border-border bg-surface px-3.5 py-2.5 shadow-warm-sm focus-within:border-terracotta/60 focus-within:ring-2 focus-within:ring-terracotta-soft">
          <MagnifyingGlass size={18} className="shrink-0 text-ink-muted" aria-hidden="true" />
          <input
            id="search-input"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search dal, paneer, tiffin, mess name..."
            className="w-full bg-transparent text-sm text-ink placeholder:text-ink-subtle focus:outline-none"
          />
          {query && (
            <button
              type="button"
              onClick={() => setQuery("")}
              aria-label="Clear search"
              className="rounded-full p-1 text-ink-muted hover:bg-surface-warm"
            >
              <X size={14} weight="bold" aria-hidden="true" />
            </button>
          )}
        </div>
      </div>

      {/* Horizontal Filter Pills */}
      <div className="no-scrollbar mt-3 flex items-center gap-2 overflow-x-auto pb-1">
        <button
          type="button"
          onClick={() => setFiltersOpen(true)}
          className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3.5 py-2 text-xs font-semibold transition-colors ${
            activeFilterCount > 0
              ? "border-terracotta-border bg-terracotta-soft text-terracotta"
              : "border-border bg-surface text-ink hover:border-border-strong"
          }`}
        >
          <FadersHorizontal size={15} weight="bold" aria-hidden="true" />
          <span>Filters{activeFilterCount > 0 ? ` (${activeFilterCount})` : ""}</span>
        </button>

        <button
          type="button"
          onClick={() => setOpenOnly((v) => !v)}
          aria-pressed={openOnly}
          className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3.5 py-2 text-xs font-semibold transition-colors ${
            openOnly
              ? "border-terracotta-border bg-terracotta-soft text-terracotta"
              : "border-border bg-surface text-ink hover:border-border-strong"
          }`}
        >
          <span
            className={`h-2 w-2 rounded-full border ${
              openOnly ? "border-terracotta bg-terracotta" : "border-ink-subtle"
            }`}
          />
          <span>Open now</span>
        </button>

        <button
          type="button"
          onClick={() =>
            setMaxDistanceKm((v) => (v === 1 ? undefined : 1))
          }
          aria-pressed={maxDistanceKm === 1}
          className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3.5 py-2 text-xs font-semibold transition-colors ${
            maxDistanceKm === 1
              ? "border-terracotta-border bg-terracotta-soft text-terracotta"
              : "border-border bg-surface text-ink hover:border-border-strong"
          }`}
        >
          <MapPin size={13} weight="fill" aria-hidden="true" />
          <span>Within 1 km</span>
        </button>

        <button
          type="button"
          onClick={() => {
            if (maxPrice === 90 && minItems === 5) {
              setMaxPrice(undefined);
              setMinItems(undefined);
              setDietary("all");
            } else {
              setDietary("veg");
              setMaxPrice(90);
              setMinItems(5);
            }
          }}
          aria-pressed={maxPrice === 90 && minItems === 5}
          className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3.5 py-2 text-xs font-semibold transition-colors ${
            maxPrice === 90 && minItems === 5
              ? "border-terracotta-border bg-terracotta-soft text-terracotta"
              : "border-border bg-surface text-ink hover:border-border-strong"
          }`}
        >
          <span>Veg · ≤ ₹90 · 5+ items</span>
        </button>
      </div>

      {/* Results meta & Sort */}
      <div className="mt-4 flex items-center justify-between gap-2">
        <p className="text-xs font-medium text-ink-muted tabular-nums sm:text-sm">
          {results.length} {results.length === 1 ? "mess" : "messes"} found
        </p>

        <label className="relative inline-flex items-center gap-1 text-xs font-semibold text-ink sm:text-sm">
          <span className="text-ink-muted font-medium">Sort:</span>
          <select
            aria-label="Sort messes"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as SortOption)}
            className="appearance-none bg-transparent pr-5 font-semibold text-ink focus:outline-none cursor-pointer"
          >
            {(Object.keys(SORT_LABELS) as SortOption[]).map((key) => (
              <option key={key} value={key}>
                {SORT_LABELS[key]}
              </option>
            ))}
          </select>
          <CaretDown
            size={13}
            weight="bold"
            className="pointer-events-none absolute right-0 text-ink-muted"
            aria-hidden="true"
          />
        </label>
      </div>

      {/* Results List */}
      {results.length === 0 ? (
        <div className="mt-8 rounded-3xl border border-dashed border-border-strong bg-surface p-8 text-center">
          <p className="text-base font-bold text-ink">
            No messes match those filters
          </p>
          <p className="mt-1 text-sm text-ink-muted">
            Try raising your max budget, expanding the radius, or clearing filters.
          </p>
          <button
            type="button"
            onClick={clearFilters}
            className="mt-4 inline-flex items-center rounded-full bg-terracotta px-5 py-2 text-sm font-semibold text-white hover:bg-terracotta-dark"
          >
            Reset filters
          </button>
        </div>
      ) : (
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          {results.map((mess) => (
            <MessCard key={mess.id} mess={mess} />
          ))}
        </div>
      )}

      {/* Filter Sheet Modal */}
      {filtersOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Filter messes"
          className="fixed inset-0 z-50 flex items-end justify-center bg-ink/40 backdrop-blur-[2px] md:items-center"
        >
          <div className="w-full max-w-md rounded-t-3xl border border-border bg-surface p-5 shadow-warm-md md:rounded-3xl">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-ink">Smart Thali Filters</h2>
              <button
                type="button"
                onClick={() => setFiltersOpen(false)}
                aria-label="Close filters"
                className="flex h-9 w-9 items-center justify-center rounded-full bg-surface-warm text-ink"
              >
                <X size={18} weight="bold" aria-hidden="true" />
              </button>
            </div>

            <div className="mt-5 space-y-5">
              <div>
                <p className="text-xs font-bold uppercase tracking-wide text-ink-muted">
                  Dietary Preference
                </p>
                <div className="mt-2 grid grid-cols-4 gap-2">
                  {(["all", "veg", "non-veg", "jain"] as const).map((opt) => (
                    <button
                      key={opt}
                      type="button"
                      onClick={() => setDietary(opt)}
                      className={`rounded-xl border px-2 py-2 text-xs font-semibold capitalize transition-colors ${
                        dietary === opt
                          ? "border-terracotta-border bg-terracotta-soft text-terracotta"
                          : "border-border bg-canvas text-ink"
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
                <div className="mt-2 grid grid-cols-5 gap-2">
                  {[undefined, 1, 3, 5, 10].map((km) => (
                    <button
                      key={String(km)}
                      type="button"
                      onClick={() => setMaxDistanceKm(km)}
                      className={`rounded-xl border px-2 py-2 text-xs font-semibold tabular-nums transition-colors ${
                        maxDistanceKm === km
                          ? "border-terracotta-border bg-terracotta-soft text-terracotta"
                          : "border-border bg-canvas text-ink"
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
                    Max Final Price (after coupon)
                  </label>
                  <span className="text-sm font-bold text-terracotta tabular-nums">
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
                  className="mt-2 w-full accent-terracotta"
                />
              </div>

              <div>
                <p className="text-xs font-bold uppercase tracking-wide text-ink-muted">
                  Minimum Verified Food Items
                </p>
                <div className="mt-2 grid grid-cols-4 gap-2">
                  {[undefined, 4, 5, 6].map((cnt) => (
                    <button
                      key={String(cnt)}
                      type="button"
                      onClick={() => setMinItems(cnt)}
                      className={`rounded-xl border px-2 py-2 text-xs font-semibold tabular-nums transition-colors ${
                        minItems === cnt
                          ? "border-terracotta-border bg-terracotta-soft text-terracotta"
                          : "border-border bg-canvas text-ink"
                      }`}
                    >
                      {cnt === undefined ? "Any" : `${cnt}+ items`}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="mt-6 flex gap-3">
              <button
                type="button"
                onClick={clearFilters}
                className="flex-1 rounded-full border border-border py-3 text-sm font-semibold text-ink hover:bg-surface-warm"
              >
                Reset
              </button>
              <button
                type="button"
                onClick={() => setFiltersOpen(false)}
                className="flex-1 rounded-full bg-terracotta py-3 text-sm font-bold text-white shadow-cta hover:bg-terracotta-dark"
              >
                Show {results.length} messes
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
        <div className="mx-auto max-w-5xl px-4 pt-6">
          <div className="h-10 w-56 animate-pulse rounded-xl bg-surface-warm" />
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-32 animate-pulse rounded-2xl bg-surface-warm" />
            ))}
          </div>
        </div>
      }
    >
      <SearchContent />
    </Suspense>
  );
}
