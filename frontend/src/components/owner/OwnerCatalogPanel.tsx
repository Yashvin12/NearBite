"use client";

import { useState } from "react";
import {
  Plus,
  Power,
  Tag,
  Trash,
  WarningCircle,
} from "@phosphor-icons/react";
import {
  createOwnerCoupon,
  createOwnerMenuItem,
  deleteOwnerMenuItem,
  updateOwnerCoupon,
  updateOwnerMenuItem,
  updateOwnerMessClosure,
  updateOwnerThali,
} from "@/lib/api";
import type {
  DietaryPref,
  DiscountType,
  OwnerCoupon,
  OwnerMenuItem,
  OwnerMess,
  OwnerThali,
} from "@/types/owner";

export function OwnerCatalogPanel({
  token,
  mess,
  thalis,
  menuItems,
  coupons,
  onChanged,
}: {
  token: string;
  mess: OwnerMess;
  thalis: OwnerThali[];
  menuItems: OwnerMenuItem[];
  coupons: OwnerCoupon[];
  onChanged: (message: string) => Promise<void> | void;
}) {
  const [error, setError] = useState<string | null>(null);
  const [priceDrafts, setPriceDrafts] = useState<Record<number, string>>({});

  // New Menu Item form
  const [itemName, setItemName] = useState("");
  const [itemDiet, setItemDiet] = useState<DietaryPref>("veg");
  const [itemQty, setItemQty] = useState("");

  // New Coupon form
  const [couponCode, setCouponCode] = useState("");
  const [couponTitle, setCouponTitle] = useState("");
  const [couponType, setCouponType] = useState<DiscountType>("flat");
  const [couponValue, setCouponValue] = useState("15");
  const [couponMin, setCouponMin] = useState("70");
  const [couponCap, setCouponCap] = useState("");

  async function runAction(fn: () => Promise<void>) {
    setError(null);
    try {
      await fn();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed");
    }
  }

  return (
    <div className="space-y-5">
      {error && (
        <div
          role="alert"
          className="flex items-center gap-2 rounded-xl border border-terracotta-border bg-terracotta-soft px-3.5 py-2.5 text-xs font-semibold text-terracotta"
        >
          <WarningCircle size={16} weight="fill" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {/* Temporary Closure */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
        <div>
          <p className="text-sm font-bold text-ink-display">Mess Availability</p>
          <p className="text-xs text-ink-muted">
            {mess.name} is currently{" "}
            <span className={mess.is_open ? "font-bold text-veg" : "font-bold text-terracotta"}>
              {mess.is_open ? "Open for orders" : "Temporarily closed"}
            </span>
          </p>
        </div>
        <button
          type="button"
          onClick={() =>
            void runAction(async () => {
              await updateOwnerMessClosure(token, mess.id, {
                is_open: !mess.is_open,
                reason: !mess.is_open ? "Reopened by owner" : "Temporary closure",
              });
              await onChanged(
                !mess.is_open ? `${mess.name} reopened.` : `${mess.name} marked temporarily closed.`,
              );
            })
          }
          className={`inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-bold text-white transition ${
            mess.is_open ? "bg-terracotta hover:bg-terracotta-dark" : "bg-veg hover:opacity-90"
          }`}
        >
          <Power size={15} weight="bold" aria-hidden="true" />
          {mess.is_open ? "Close Temporarily" : "Reopen Mess"}
        </button>
      </div>

      {/* Thalis */}
      <section className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
        <h3 className="text-sm font-bold text-ink-display">Thalis & Pricing</h3>
        <div className="mt-3 divide-y divide-border">
          {thalis.map((thali) => {
            const draft = priceDrafts[thali.id] ?? String(thali.original_price);
            return (
              <div
                key={thali.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3"
              >
                <div>
                  <p className="text-sm font-semibold text-ink">{thali.name}</p>
                  <p className="text-[11px] uppercase text-ink-muted">
                    {thali.dietary_preference} ·{" "}
                    <span className={thali.is_available ? "text-veg" : "text-terracotta"}>
                      {thali.is_available ? "Available" : "Unavailable"}
                    </span>
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <label htmlFor={`thali-price-${thali.id}`} className="sr-only">
                    Price for {thali.name}
                  </label>
                  <input
                    id={`thali-price-${thali.id}`}
                    type="number"
                    min={1}
                    step="1"
                    value={draft}
                    onChange={(e) =>
                      setPriceDrafts((prev) => ({ ...prev, [thali.id]: e.target.value }))
                    }
                    className="w-24 rounded-lg border border-border-strong bg-canvas px-2.5 py-1.5 text-xs font-semibold text-ink tabular-nums"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      void runAction(async () => {
                        const parsed = Number(draft);
                        if (!Number.isFinite(parsed) || parsed <= 0) {
                          throw new Error("Enter a valid positive price");
                        }
                        await updateOwnerThali(token, thali.id, { original_price: parsed });
                        await onChanged(`Updated price for ${thali.name} to ₹${parsed}.`);
                      })
                    }
                    className="rounded-full border border-terracotta-border bg-terracotta-soft px-3 py-1.5 text-xs font-bold text-terracotta"
                  >
                    Save ₹
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      void runAction(async () => {
                        await updateOwnerThali(token, thali.id, {
                          is_available: !thali.is_available,
                        });
                        await onChanged(
                          `${thali.name} marked ${!thali.is_available ? "available" : "unavailable"}.`,
                        );
                      })
                    }
                    className="rounded-full border border-border-strong bg-canvas px-3 py-1.5 text-xs font-semibold text-ink-muted hover:text-ink"
                  >
                    {thali.is_available ? "Mark Sold Out" : "Mark Available"}
                  </button>
                </div>
              </div>
            );
          })}
          {thalis.length === 0 && (
            <p className="py-4 text-xs text-ink-muted">No thalis configured for this mess.</p>
          )}
        </div>
      </section>

      {/* Menu Items */}
      <section className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
        <h3 className="text-sm font-bold text-ink-display">Menu Items</h3>
        <form
          className="mt-3 grid gap-2 sm:grid-cols-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (!itemName.trim()) return;
            void runAction(async () => {
              await createOwnerMenuItem(token, mess.id, {
                name: itemName.trim(),
                dietary_preference: itemDiet,
                quantity_note: itemQty.trim() || undefined,
              });
              setItemName("");
              setItemQty("");
              await onChanged("Menu item added.");
            });
          }}
        >
          <input
            type="text"
            aria-label="New menu item name"
            value={itemName}
            onChange={(e) => setItemName(e.target.value)}
            placeholder="Item name (e.g. Dal Tadka)"
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink"
          />
          <input
            type="text"
            aria-label="Menu item quantity note"
            value={itemQty}
            onChange={(e) => setItemQty(e.target.value)}
            placeholder="Qty note (e.g. 1 bowl)"
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink"
          />
          <select
            aria-label="Dietary preference"
            value={itemDiet}
            onChange={(e) => setItemDiet(e.target.value as DietaryPref)}
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink"
          >
            <option value="veg">Veg</option>
            <option value="jain">Jain</option>
            <option value="non-veg">Non-Veg</option>
          </select>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1 rounded-xl bg-terracotta px-3 py-2 text-xs font-bold text-white hover:bg-terracotta-dark"
          >
            <Plus size={14} weight="bold" aria-hidden="true" />
            Add Item
          </button>
        </form>

        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {menuItems.map((item) => (
            <div
              key={item.id}
              className="flex items-center justify-between gap-2 rounded-xl border border-border bg-canvas px-3 py-2"
            >
              <div>
                <p className="text-xs font-semibold text-ink">{item.name}</p>
                <p className="text-[10px] uppercase text-ink-muted">
                  {item.dietary_preference}
                  {item.quantity_note ? ` · ${item.quantity_note}` : ""}
                </p>
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() =>
                    void runAction(async () => {
                      await updateOwnerMenuItem(token, item.id, {
                        is_available: !item.is_available,
                      });
                      await onChanged(`${item.name} availability updated.`);
                    })
                  }
                  className={`rounded-full px-2.5 py-1 text-[10px] font-bold ${
                    item.is_available ? "bg-veg-soft text-veg" : "bg-surface-warm text-ink-muted"
                  }`}
                >
                  {item.is_available ? "Available" : "Off"}
                </button>
                <button
                  type="button"
                  aria-label={`Delete ${item.name}`}
                  onClick={() =>
                    void runAction(async () => {
                      await deleteOwnerMenuItem(token, item.id);
                      await onChanged(`${item.name} removed.`);
                    })
                  }
                  className="rounded-full p-1 text-ink-subtle hover:text-terracotta"
                >
                  <Trash size={14} weight="bold" aria-hidden="true" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Coupons */}
      <section className="rounded-2xl border border-border bg-surface p-4 shadow-warm-sm">
        <h3 className="flex items-center gap-1.5 text-sm font-bold text-ink-display">
          <Tag size={15} weight="fill" className="text-terracotta" aria-hidden="true" />
          Coupons
        </h3>
        <form
          className="mt-3 grid gap-2 sm:grid-cols-6"
          onSubmit={(e) => {
            e.preventDefault();
            if (!couponCode.trim() || !couponTitle.trim()) return;
            void runAction(async () => {
              await createOwnerCoupon(token, mess.id, {
                code: couponCode.trim().toUpperCase(),
                title: couponTitle.trim(),
                discount_type: couponType,
                discount_value: Number(couponValue),
                min_order_value: Number(couponMin || 0),
                max_discount_cap: couponCap ? Number(couponCap) : undefined,
              });
              setCouponCode("");
              setCouponTitle("");
              setCouponCap("");
              await onChanged("Coupon created and customers notified.");
            });
          }}
        >
          <input
            type="text"
            aria-label="Coupon code"
            value={couponCode}
            onChange={(e) => setCouponCode(e.target.value)}
            placeholder="CODE (e.g. LUNCH15)"
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 font-mono text-xs uppercase text-ink"
          />
          <input
            type="text"
            aria-label="Coupon title"
            value={couponTitle}
            onChange={(e) => setCouponTitle(e.target.value)}
            placeholder="Title (e.g. Flat ₹15 off)"
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink"
          />
          <select
            aria-label="Discount type"
            value={couponType}
            onChange={(e) => setCouponType(e.target.value as DiscountType)}
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink"
          >
            <option value="flat">Flat ₹</option>
            <option value="percent">Percent %</option>
          </select>
          <input
            type="number"
            aria-label="Discount value"
            min={1}
            value={couponValue}
            onChange={(e) => setCouponValue(e.target.value)}
            placeholder="Value"
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink tabular-nums"
          />
          <input
            type="number"
            aria-label="Minimum order value"
            min={0}
            value={couponMin}
            onChange={(e) => setCouponMin(e.target.value)}
            placeholder="Min ₹"
            className="rounded-xl border border-border-strong bg-canvas px-3 py-2 text-xs text-ink tabular-nums"
          />
          <div className="flex gap-1.5">
            <input
              type="number"
              aria-label="Maximum discount cap"
              min={1}
              value={couponCap}
              onChange={(e) => setCouponCap(e.target.value)}
              placeholder="Cap ₹"
              className="w-20 rounded-xl border border-border-strong bg-canvas px-2.5 py-2 text-xs text-ink tabular-nums"
            />
            <button
              type="submit"
              className="flex-1 rounded-xl bg-terracotta px-3 py-2 text-xs font-bold text-white hover:bg-terracotta-dark"
            >
              Create
            </button>
          </div>
        </form>

        <div className="mt-3 divide-y divide-border">
          {coupons.map((coupon) => (
            <div
              key={coupon.id}
              className="flex flex-wrap items-center justify-between gap-2 py-2.5"
            >
              <div>
                <span className="font-mono text-xs font-bold text-terracotta">
                  {coupon.code}
                </span>
                <span className="ml-2 text-xs font-medium text-ink">{coupon.title}</span>
                <p className="text-[11px] text-ink-muted tabular-nums">
                  Used {coupon.usage_count}/{coupon.usage_limit} · Min ₹{coupon.min_order_value}
                </p>
              </div>
              <button
                type="button"
                onClick={() =>
                  void runAction(async () => {
                    await updateOwnerCoupon(token, coupon.id, { is_active: !coupon.is_active });
                    await onChanged(`Coupon ${coupon.code} ${!coupon.is_active ? "activated" : "paused"}.`);
                  })
                }
                className={`rounded-full px-3 py-1 text-[11px] font-bold ${
                  coupon.is_active
                    ? "bg-veg-soft text-veg"
                    : "border border-border bg-surface-warm text-ink-muted"
                }`}
              >
                {coupon.is_active ? "Active" : "Paused"}
              </button>
            </div>
          ))}
          {coupons.length === 0 && (
            <p className="py-3 text-xs text-ink-muted">No coupons created yet.</p>
          )}
        </div>
      </section>
    </div>
  );
}
