"use client";

import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { useEffect, useRef } from "react";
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

export function DiscoveryMap({
  center,
  radiusKm,
  messes,
  selectedIds = [],
}: DiscoveryMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [center.lat, center.lng],
      zoom: radiusKm ? (radiusKm <= 1 ? 15 : radiusKm <= 3 ? 13.5 : radiusKm <= 5 ? 12.5 : 11.5) : 14,
      zoomControl: true,
      scrollWheelZoom: true,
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
    const group = layerGroupRef.current;
    if (!map || !group) return;

    group.clearLayers();

    // Origin marker
    const originIcon = L.divIcon({
      className: "",
      html: `<div style="width:16px;height:16px;border-radius:9999px;background:#2B1B14;border:3px solid #FAF6F2;box-shadow:0 2px 6px rgba(43,27,20,0.35);"></div>`,
      iconSize: [16, 16],
      iconAnchor: [8, 8],
    });
    L.marker([center.lat, center.lng], { icon: originIcon, zIndexOffset: 500 })
      .bindPopup(
        `<div style="font-family:inherit;font-size:12px;color:#2B1B14;"><strong>Your search center</strong></div>`,
      )
      .addTo(group);

    // Radius circle in terracotta spice
    if (radiusKm && radiusKm > 0) {
      const circle = L.circle([center.lat, center.lng], {
        radius: radiusKm * 1000,
        color: "#B84A27",
        weight: 2,
        opacity: 0.75,
        fillColor: "#B84A27",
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
        ? "#1F7A46"
        : mess.isOpen
          ? isLowest
            ? "#B84A27"
            : "#FFFFFF"
          : "#ECE3DA";
      const fg = isSelected || (mess.isOpen && isLowest) ? "#FFFFFF" : "#2B1B14";
      const border = isSelected
        ? "#1F7A46"
        : isLowest
          ? "#9E3C1D"
          : mess.isOpen
            ? "#B84A27"
            : "#78675F";

      const pinIcon = L.divIcon({
        className: "",
        html: `<div style="display:inline-flex;align-items:center;justify-content:center;padding:4px 9px;border-radius:9999px;background:${bg};color:${fg};border:2px solid ${border};font-weight:800;font-size:12px;line-height:1;font-variant-numeric:tabular-nums;box-shadow:0 3px 10px rgba(43,27,20,0.2);white-space:nowrap;">${escapeHtml(formatCurrency(mess.pricing.finalPrice))}</div>`,
        iconSize: [52, 26],
        iconAnchor: [26, 13],
      });

      const discountLine =
        mess.pricing.discountAmount > 0 && mess.pricing.appliedCoupon
          ? `<div style="margin-top:4px;font-size:11px;font-weight:700;color:#B84A27;">${escapeHtml(mess.pricing.appliedCoupon.code)} (−${escapeHtml(formatCurrency(mess.pricing.discountAmount))}) · was <span style="text-decoration:line-through;color:#78675F;">${escapeHtml(formatCurrency(mess.pricing.originalPrice))}</span></div>`
          : "";

      const popupHtml = `
        <div style="min-width:190px;font-family:inherit;color:#2B1B14;">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
            <strong style="font-size:14px;">${escapeHtml(mess.name)}</strong>
            <span style="font-size:11px;font-weight:700;color:${mess.isOpen ? "#1F7A46" : "#78675F"};">${mess.isOpen ? "Open" : "Closed"}</span>
          </div>
          <div style="margin-top:4px;font-size:12px;color:#78675F;font-variant-numeric:tabular-nums;">
            ${escapeHtml(formatDistance(mess.distanceMeters))} · ${mess.verifiedItemCount} items · Rating ${mess.ratings.overall.toFixed(1)}
          </div>
          <div style="margin-top:6px;font-size:16px;font-weight:800;color:#2B1B14;font-variant-numeric:tabular-nums;">
            ${escapeHtml(formatCurrency(mess.pricing.finalPrice))} <span style="font-size:11px;font-weight:500;color:#78675F;">effective / meal</span>
          </div>
          ${discountLine}
          <a href="/messes/${encodeURIComponent(mess.id)}" style="display:inline-block;margin-top:8px;padding:5px 12px;border-radius:9999px;background:#B84A27;color:#FFFFFF;font-size:12px;font-weight:700;text-decoration:none;">View mess &amp; menu</a>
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
    <div className="overflow-hidden rounded-3xl border border-border bg-surface shadow-warm-sm">
      <div
        ref={containerRef}
        aria-label="Interactive map of nearby messes"
        className="h-[440px] w-full z-0"
      />
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border bg-surface px-4 py-2.5 text-xs text-ink-muted">
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-terracotta" />
            Lowest effective price
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full border-2 border-terracotta bg-surface" />
            Open mess
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-ink" />
            Search center
          </span>
        </div>
        {radiusKm ? (
          <span className="font-semibold text-terracotta tabular-nums">
            Showing {radiusKm} km radius
          </span>
        ) : (
          <span className="tabular-nums">Pins show coupon-adjusted price</span>
        )}
      </div>
    </div>
  );
}
