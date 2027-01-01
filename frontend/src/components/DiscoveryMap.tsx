"use client";

import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { useEffect, useRef, useState } from "react";
import { formatCurrency, formatDistance } from "@/lib/pricing";
import type { RankedMess } from "@/types/nearbite";

interface DiscoveryMapProps {
  center: { lat: number; lng: number };
  radiusKm?: number;
  messes: RankedMess[];
  selectedIds?: string[];
}

function escapeHtml(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

const TOKENS = {
  brand: "#D22F3C",
  brandDark: "#B0222E",
  ink: "#1C1C1C",
  muted: "#5E626E",
  veg: "#1F7A46",
  surface: "#FFFFFF",
  surfaceMuted: "#F4F4F6",
  border: "#E5E7EB",
};

export function DiscoveryMap({
  center,
  radiusKm,
  messes,
  selectedIds = [],
}: DiscoveryMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);
  const [panUnlocked, setPanUnlocked] = useState(false);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [center.lat, center.lng],
      zoom: radiusKm ? (radiusKm <= 1 ? 15 : radiusKm <= 3 ? 13.5 : radiusKm <= 5 ? 12.5 : 11.5) : 14,
      zoomControl: true,
      scrollWheelZoom: false,
      dragging: !L.Browser.mobile,
      tapHold: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    mapRef.current = map;
    layerGroupRef.current = L.layerGroup().addTo(map);

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !L.Browser.mobile) return;
    if (panUnlocked) {
      map.dragging.enable();
    } else {
      map.dragging.disable();
    }
  }, [panUnlocked]);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) return;

    group.clearLayers();

    // Origin marker
    const originIcon = L.divIcon({
      className: "",
      html: `<div style="width:16px;height:16px;border-radius:9999px;background:${TOKENS.ink};border:3px solid ${TOKENS.surface};box-shadow:0 2px 6px rgba(28,28,28,0.3);"></div>`,
      iconSize: [16, 16],
      iconAnchor: [8, 8],
    });
    L.marker([center.lat, center.lng], { icon: originIcon, zIndexOffset: 500 })
      .bindPopup(
        `<div style="font-family:inherit;font-size:12px;color:${TOKENS.ink};"><strong>Your search center</strong></div>`,
      )
      .addTo(group);

    // Radius circle in brand crimson
    if (radiusKm && radiusKm > 0) {
      const circle = L.circle([center.lat, center.lng], {
        radius: radiusKm * 1000,
        color: TOKENS.brand,
        weight: 2,
        opacity: 0.75,
        fillColor: TOKENS.brand,
        fillOpacity: 0.08,
        dashArray: "6 6",
      }).addTo(group);
      map.fitBounds(circle.getBounds(), { padding: [28, 28], maxZoom: 15 });
    } else if (messes.length > 0) {
      const bounds = L.latLngBounds([
        [center.lat, center.lng],
        ...messes.map((m): [number, number] => [m.coordinates.lat, m.coordinates.lng]),
      ]);
      map.fitBounds(bounds, { padding: [36, 36], maxZoom: 15 });
    } else {
      map.setView([center.lat, center.lng], 14);
    }

    const lowestPrice =
      messes.length > 0 ? Math.min(...messes.map((m) => m.pricing.finalPrice)) : null;

    for (const mess of messes) {
      const isLowest = lowestPrice !== null && mess.pricing.finalPrice === lowestPrice;
      const isSelected = selectedIds.includes(mess.id);
      const bg = isSelected
        ? TOKENS.veg
        : mess.isOpen
          ? isLowest
            ? TOKENS.brand
            : TOKENS.surface
          : TOKENS.surfaceMuted;
      const fg = isSelected || (mess.isOpen && isLowest) ? TOKENS.surface : TOKENS.ink;
      const border = isSelected
        ? TOKENS.veg
        : isLowest
          ? TOKENS.brandDark
          : mess.isOpen
            ? TOKENS.brand
            : TOKENS.muted;

      const pinIcon = L.divIcon({
        className: "",
        html: `<div style="display:inline-flex;align-items:center;justify-content:center;padding:4px 9px;border-radius:9999px;background:${bg};color:${fg};border:2px solid ${border};font-weight:800;font-size:12px;line-height:1;font-variant-numeric:tabular-nums;box-shadow:0 2px 8px rgba(28,28,28,0.18);white-space:nowrap;">${escapeHtml(formatCurrency(mess.pricing.finalPrice))}</div>`,
        iconSize: [54, 28],
        iconAnchor: [27, 14],
      });

      const discountLine =
        mess.pricing.discountAmount > 0 && mess.pricing.appliedCoupon
          ? `<div style="margin-top:4px;font-size:11px;font-weight:700;color:${TOKENS.brand};">${escapeHtml(mess.pricing.appliedCoupon.code)} (−${escapeHtml(formatCurrency(mess.pricing.discountAmount))}) · was <span style="text-decoration:line-through;color:${TOKENS.muted};">${escapeHtml(formatCurrency(mess.pricing.originalPrice))}</span></div>`
          : "";

      const popupHtml = `
        <div style="min-width:196px;font-family:inherit;color:${TOKENS.ink};">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
            <strong style="font-size:14px;">${escapeHtml(mess.name)}</strong>
            <span style="display:inline-flex;align-items:center;padding:2px 6px;border-radius:5px;background:${mess.isOpen ? TOKENS.veg : TOKENS.surfaceMuted};color:${mess.isOpen ? TOKENS.surface : TOKENS.muted};font-size:10px;font-weight:700;">${mess.ratings.overall.toFixed(1)} ★</span>
          </div>
          <div style="margin-top:4px;font-size:12px;color:${TOKENS.muted};font-variant-numeric:tabular-nums;">
            ${escapeHtml(formatDistance(mess.distanceMeters))} · ${mess.isOpen ? "Open" : "Closed"} · ${mess.verifiedItemCount} items
          </div>
          <div style="margin-top:6px;font-size:16px;font-weight:800;color:${TOKENS.ink};font-variant-numeric:tabular-nums;">
            ${escapeHtml(formatCurrency(mess.pricing.finalPrice))} <span style="font-size:11px;font-weight:500;color:${TOKENS.muted};">effective / meal</span>
          </div>
          ${discountLine}
          <a href="/messes/${encodeURIComponent(mess.id)}" style="display:inline-block;margin-top:8px;padding:7px 14px;border-radius:8px;background:${TOKENS.brand};color:${TOKENS.surface};font-size:12px;font-weight:700;text-decoration:none;">View mess &amp; menu</a>
        </div>
      `;

      L.marker([mess.coordinates.lat, mess.coordinates.lng], {
        icon: pinIcon,
        zIndexOffset: isLowest ? 300 : 100,
      })
        .bindPopup(popupHtml)
        .addTo(group);
    }
  }, [center.lat, center.lng, radiusKm, messes, selectedIds]);

  return (
    <div className="relative overflow-hidden rounded-2xl border border-border bg-surface">
      <div
        ref={containerRef}
        aria-label="Interactive map of nearby messes"
        className={`z-0 h-[380px] w-full sm:h-[440px] ${panUnlocked ? "touch-none" : "touch-pan-y"}`}
      />
      <button
        type="button"
        onClick={() => setPanUnlocked((prev) => !prev)}
        aria-pressed={panUnlocked}
        className="absolute right-3 top-3 z-[400] inline-flex min-h-[40px] items-center rounded-lg border border-border bg-surface/95 px-3 text-xs font-bold text-ink shadow-warm-sm backdrop-blur-sm md:hidden"
      >
        {panUnlocked ? "Lock map scroll" : "Pan map"}
      </button>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border bg-surface-subtle px-4 py-2.5 text-xs text-ink-muted">
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-brand" />
            Lowest Effective Price
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full border-2 border-brand bg-surface" />
            Open Mess
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-ink" />
            Search center
          </span>
        </div>
        {radiusKm ? (
          <span className="font-bold text-brand tabular-nums">
            Showing {radiusKm} km radius
          </span>
        ) : (
          <span className="tabular-nums">Pins show Coupon-adjusted price</span>
        )}
      </div>
    </div>
  );
}
