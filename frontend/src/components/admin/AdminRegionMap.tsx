"use client";

import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { useEffect, useRef, useState } from "react";
import { Warning } from "@phosphor-icons/react";
import type { AdminMapData } from "@/types/admin";

function escapeHtml(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatInr(amount: number | null): string {
  if (amount === null) return "—";
  return `₹${Math.round(amount)}`;
}

export function AdminRegionMap({ mapData }: { mapData: AdminMapData | null }) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  const [showMesses, setShowMesses] = useState(true);
  const [activeOnly, setActiveOnly] = useState(false);
  const [showAffordableZones, setShowAffordableZones] = useState(true);
  const [showDemandDensity, setShowDemandDensity] = useState(true);
  const [showUnderserved, setShowUnderserved] = useState(true);
  const [highlyRatedOnly, setHighlyRatedOnly] = useState(false);

  useEffect(() => {
    if (!containerRef.current || mapRef.current || !mapData) return;

    const map = L.map(containerRef.current, {
      center: [mapData.region.center_lat, mapData.region.center_lng],
      zoom: 11,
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
  }, [mapData]);

  // Fit bounds only when the region geometry changes, never on layer toggles.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapData) return;
    const { region } = mapData;
    const bounds = L.circle([region.center_lat, region.center_lng], {
      radius: region.radius_km * 1000,
    }).getBounds();
    map.fitBounds(bounds, { padding: [24, 24], maxZoom: 14 });
  }, [
    mapData?.region.id,
    mapData?.region.center_lat,
    mapData?.region.center_lng,
    mapData?.region.radius_km,
  ]);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group || !mapData) return;

    group.clearLayers();

    const { region, messes, affordable_zones, demand_density, underserved_areas } = mapData;

    // Region center & configurable radius boundary
    L.circle([region.center_lat, region.center_lng], {
      radius: region.radius_km * 1000,
      color: "#D22F3C",
      weight: 2,
      opacity: 0.8,
      fillColor: "#D22F3C",
      fillOpacity: 0.04,
      dashArray: "8 6",
    }).addTo(group);

    const centerIcon = L.divIcon({
      className: "",
      html: `<div style="width:14px;height:14px;border-radius:9999px;background:#1C1C1C;border:3px solid #FFFFFF;box-shadow:0 2px 6px rgba(28,28,28,0.3);"></div>`,
      iconSize: [14, 14],
      iconAnchor: [7, 7],
    });
    L.marker([region.center_lat, region.center_lng], { icon: centerIcon, zIndexOffset: 600 })
      .bindPopup(
        `<div style="font-family:inherit;font-size:12px;color:#1C1C1C;"><strong>${escapeHtml(region.name)}</strong><br/>Assigned radius: ${region.radius_km} km</div>`,
      )
      .addTo(group);

    // Affordable zones (soft green halo)
    if (showAffordableZones) {
      for (const zone of affordable_zones) {
        L.circle([zone.lat, zone.lng], {
          radius: 900,
          color: "#1F7A46",
          weight: 1.5,
          opacity: 0.6,
          fillColor: "#1F7A46",
          fillOpacity: 0.14,
        })
          .bindPopup(
            `<div style="font-family:inherit;font-size:12px;color:#1C1C1C;"><strong>Affordable Zone: ${escapeHtml(zone.locality)}</strong><br/>Avg effective price: ₹${Math.round(zone.avg_effective_price)}<br/>Active messes: ${zone.active_mess_count} / ${zone.mess_count}</div>`,
          )
          .addTo(group);
      }
    }

    // Demand density bubbles (brand crimson proportional circles)
    if (showDemandDensity) {
      for (const point of demand_density) {
        if (point.demand_score <= 0) continue;
        const radiusMeters = 350 + point.demand_intensity * 900;
        L.circle([point.lat, point.lng], {
          radius: radiusMeters,
          color: "#D22F3C",
          weight: 1,
          opacity: 0.45,
          fillColor: "#D22F3C",
          fillOpacity: 0.12 + point.demand_intensity * 0.18,
        })
          .bindPopup(
            `<div style="font-family:inherit;font-size:12px;color:#1C1C1C;"><strong>Demand Density: ${escapeHtml(point.locality)}</strong><br/>Orders: ${point.order_count} · Verified visits: ${point.visit_count}<br/>Intensity: ${Math.round(point.demand_intensity * 100)}%</div>`,
          )
          .addTo(group);
      }
    }

    // Underserved areas (amber dashed circle + pin)
    if (showUnderserved) {
      for (const area of underserved_areas) {
        const stroke = area.severity === "high" ? "#D22F3C" : "#D97706";
        L.circle([area.lat, area.lng], {
          radius: 750,
          color: stroke,
          weight: 2,
          dashArray: "5 5",
          fillColor: "#FFF1F2",
          fillOpacity: 0.42,
        })
          .bindPopup(
            `<div style="font-family:inherit;font-size:12px;color:#1C1C1C;min-width:180px;"><strong>Underserved Area: ${escapeHtml(area.locality)}</strong><br/><span style="color:${stroke};font-weight:700;text-transform:uppercase;">${escapeHtml(area.severity)} priority</span><br/>${escapeHtml(area.reason)}<br/>Active messes: ${area.active_mess_count} · Affordable Veg Thalis: ${area.affordable_veg_thali_count}</div>`,
          )
          .addTo(group);

        const flagIcon = L.divIcon({
          className: "",
          html: `<div style="display:inline-flex;align-items:center;justify-content:center;padding:2px 7px;border-radius:9999px;background:#FFF1F2;color:#1C1C1C;border:1.5px solid ${stroke};font-size:10px;font-weight:800;white-space:nowrap;">Gap: ${escapeHtml(area.locality)}</div>`,
          iconSize: [110, 20],
          iconAnchor: [55, 10],
        });
        L.marker([area.lat, area.lng], { icon: flagIcon, zIndexOffset: 250 })
          .bindPopup(
            `<div style="font-family:inherit;font-size:12px;color:#1C1C1C;"><strong>${escapeHtml(area.locality)}</strong><br/>${escapeHtml(area.reason)}</div>`,
          )
          .addTo(group);
      }
    }

    // Mess markers (active requires both open and approved verification)
    if (showMesses) {
      const visibleMesses = messes.filter((m) => {
        const isActive = m.is_open && m.verification_status === "approved";
        if (activeOnly && !isActive) return false;
        if (highlyRatedOnly && !m.is_highly_rated) return false;
        return true;
      });

      for (const m of visibleMesses) {
        const isActive = m.is_open && m.verification_status === "approved";
        const bg = !isActive
          ? "#F4F4F6"
          : m.is_highly_rated
            ? "#D97706"
            : m.is_affordable
              ? "#1F7A46"
              : "#FFFFFF";
        const fg = !isActive
          ? "#5E626E"
          : m.is_highly_rated || m.is_affordable
            ? "#FFFFFF"
            : "#1C1C1C";
        const border = !isActive
          ? "#5E626E"
          : "#1C1C1C";

        const badgeIcon = L.divIcon({
          className: "",
          html: `<div style="display:inline-flex;align-items:center;gap:4px;padding:3px 8px;border-radius:9999px;background:${bg};color:${fg};border:2px solid ${border};font-weight:800;font-size:11px;font-variant-numeric:tabular-nums;box-shadow:0 2px 8px rgba(28,28,28,0.18);white-space:nowrap;">${escapeHtml(formatInr(m.lowest_effective_price))}</div>`,
          iconSize: [52, 24],
          iconAnchor: [26, 12],
        });

        const badges: string[] = [];
        if (m.is_verified) badges.push("Verified");
        else badges.push(m.verification_status.toUpperCase());
        if (m.is_highly_rated) badges.push(`Top Rated (${m.avg_rating.toFixed(1)})`);
        if (m.is_affordable) badges.push("Affordable");
        if (m.has_active_offer) badges.push(`${m.active_coupon_count} offer(s)`);

        const popupHtml = `
          <div style="font-family:inherit;color:#1C1C1C;min-width:210px;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
              <strong style="font-size:13px;">${escapeHtml(m.name)}</strong>
              <span style="font-size:10px;font-weight:700;color:${m.is_open ? "#1F7A46" : "#5E626E"};">${m.is_open ? "OPEN" : "CLOSED"}</span>
            </div>
            <div style="margin-top:3px;font-size:11px;color:#5E626E;font-variant-numeric:tabular-nums;">
              ${escapeHtml(m.locality)} · ${m.distance_km.toFixed(1)} km from center
            </div>
            <div style="margin-top:5px;font-size:11px;font-weight:600;color:#1C1C1C;">
              ${escapeHtml(badges.join(" · "))}
            </div>
            <div style="margin-top:6px;font-size:12px;font-variant-numeric:tabular-nums;">
              Effective: <strong>${escapeHtml(formatInr(m.lowest_effective_price))}</strong>
              ${m.lowest_original_price !== null && m.lowest_effective_price !== null && m.lowest_effective_price < m.lowest_original_price ? ` <span style="color:#5E626E;text-decoration:line-through;">${escapeHtml(formatInr(m.lowest_original_price))}</span>` : ""}
            </div>
            <div style="margin-top:3px;font-size:11px;color:#5E626E;font-variant-numeric:tabular-nums;">
              ${m.order_count} orders · ${m.visit_count} visits · ${m.open_complaint_count} open complaint(s)
            </div>
          </div>
        `;

        L.marker([m.lat, m.lng], { icon: badgeIcon, zIndexOffset: 400 })
          .bindPopup(popupHtml)
          .addTo(group);
      }
    }
  }, [mapData, showMesses, activeOnly, showAffordableZones, showDemandDensity, showUnderserved, highlyRatedOnly]);

  if (!mapData) {
    return (
      <div className="h-[460px] w-full animate-pulse rounded-3xl border border-border bg-surface-warm" />
    );
  }

  const toggles = [
    { label: "Mess pins", active: showMesses, toggle: () => setShowMesses((v) => !v) },
    { label: "Active only", active: activeOnly, toggle: () => setActiveOnly((v) => !v) },
    {
      label: "Highly rated only (≥ 4.0)",
      active: highlyRatedOnly,
      toggle: () => setHighlyRatedOnly((v) => !v),
    },
    {
      label: "Affordable zones",
      active: showAffordableZones,
      toggle: () => setShowAffordableZones((v) => !v),
    },
    {
      label: "Demand density",
      active: showDemandDensity,
      toggle: () => setShowDemandDensity((v) => !v),
    },
    {
      label: `Underserved Areas (${mapData.underserved_areas.length})`,
      active: showUnderserved,
      toggle: () => setShowUnderserved((v) => !v),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        {toggles.map((item) => (
          <button
            key={item.label}
            type="button"
            onClick={item.toggle}
            className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
              item.active
                ? "border-terracotta bg-terracotta text-white"
                : "border-border bg-surface text-ink-muted hover:border-border-strong"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      <div className="overflow-hidden rounded-3xl border border-border bg-surface shadow-warm-sm">
        <div
          ref={containerRef}
          aria-label="Regional Admin oversight map"
          className="h-[460px] w-full z-0"
        />
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border bg-surface px-4 py-2.5 text-[11px] text-ink-muted">
          <div className="flex flex-wrap items-center gap-3">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-amber" />
              Highly rated (≥ 4.0)
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-veg" />
              Affordable (≤ ₹90)
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full border border-ink-muted bg-border" />
              Inactive / Closed
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full border border-dashed border-terracotta bg-amber-soft" />
              Underserved Area
            </span>
          </div>
          <span className="font-semibold text-terracotta tabular-nums">
            {mapData.region.name} · {mapData.region.radius_km} km radius
          </span>
        </div>
      </div>

      {mapData.underserved_areas.length > 0 && (
        <section className="space-y-2.5">
          <h3 className="flex items-center gap-1.5 text-sm font-bold text-ink-display">
            <Warning size={16} weight="fill" className="text-amber" aria-hidden="true" />
            Underserved Areas inside {mapData.region.name}
          </h3>
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {mapData.underserved_areas.map((area) => (
              <div
                key={area.locality}
                className="rounded-2xl border border-border bg-surface p-3.5 shadow-warm-sm"
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="text-sm font-bold text-ink">{area.locality}</p>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                      area.severity === "high"
                        ? "bg-terracotta-soft text-terracotta"
                        : "bg-amber-soft text-amber"
                    }`}
                  >
                    {area.severity}
                  </span>
                </div>
                <p className="mt-1 text-xs text-ink-muted">{area.reason}</p>
                <p className="mt-2 text-[11px] font-medium text-ink-subtle tabular-nums">
                  {area.active_mess_count} active messes · {area.affordable_veg_thali_count}{" "}
                  affordable Veg Thalis · {area.demand_count} demand events
                </p>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
