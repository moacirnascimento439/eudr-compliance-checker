"use client";

import type { Feature, FeatureCollection } from "geojson";
import type { Map as MapLibreMap, StyleSpecification } from "maplibre-gl";
import { type CSSProperties, useEffect, useRef, useState } from "react";
import type { PlotStatus } from "@/lib/api";
import { bboxOf } from "@/lib/geo";
import { formatHa, formatPct, STATUS } from "@/lib/status";

type Basemap = "satellite" | "streets";

interface Props {
  plots: FeatureCollection;
  alerts: FeatureCollection;
  visibleStatuses: PlotStatus[];
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}

const ALERT_AFTER = "#7f1d1d";
const ALERT_BEFORE = "#6b7280";

// Raster basemaps that need no API key. Attribution is shown by MapLibre's control.
const BASE_STYLE: StyleSpecification = {
  version: 8,
  sources: {
    satellite: {
      type: "raster",
      tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"],
      tileSize: 256,
      maxzoom: 19,
      attribution: "Imagery © Esri, Maxar, Earthstar Geographics",
    },
    streets: {
      type: "raster",
      tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
      tileSize: 256,
      maxzoom: 19,
      attribution: "© OpenStreetMap contributors",
    },
  },
  layers: [
    { id: "background", type: "background", paint: { "background-color": "#dfe3da" } },
    { id: "satellite", type: "raster", source: "satellite" },
    { id: "streets", type: "raster", source: "streets", layout: { visibility: "none" } },
  ],
};

const statusColor = [
  "match",
  ["get", "status"],
  "FLAGGED", STATUS.FLAGGED.color,
  "REVIEW", STATUS.REVIEW.color,
  STATUS.CLEAR.color,
] as const;

/** Builds popup content with DOM nodes (never innerHTML): plot ids come from user uploads. */
function popupContent(props: Record<string, unknown>): HTMLElement {
  const root = document.createElement("div");
  const title = document.createElement("div");
  title.className = "popup-title";
  title.textContent = String(props.external_id);
  const status = props.status as PlotStatus;
  const badge = document.createElement("span");
  badge.className = "badge";
  badge.style.setProperty("--c", STATUS[status].color);
  badge.textContent = STATUS[status].label;
  title.append(badge);

  const grid = document.createElement("div");
  grid.className = "popup-grid";
  const rows: [string, string][] = [
    ["Area", formatHa(Number(props.area_ha))],
    ["Overlap", `${formatHa(Number(props.overlap_ha))} (${formatPct(Number(props.overlap_pct))})`],
    ["Alerts", String(props.alerts_count)],
    ["First alert", props.first_alert_on ? String(props.first_alert_on) : "—"],
  ];
  for (const [k, v] of rows) {
    const key = document.createElement("span");
    key.className = "muted";
    key.textContent = k;
    const val = document.createElement("span");
    val.textContent = v;
    grid.append(key, val);
  }
  root.append(title, grid);
  return root;
}

export function ResultsMap({ plots, alerts, visibleStatuses, selectedId, onSelect }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const onSelectRef = useRef(onSelect);
  const selectedRef = useRef<string | null>(null);
  const [ready, setReady] = useState(false);
  const [basemap, setBasemap] = useState<Basemap>("satellite");

  useEffect(() => {
    onSelectRef.current = onSelect;
  }, [onSelect]);

  // Create the map once. MapLibre needs `window`, so it is imported on the client only.
  useEffect(() => {
    let cancelled = false;
    let map: MapLibreMap | undefined;

    (async () => {
      const maplibre = await import("maplibre-gl");
      if (cancelled || !containerRef.current) return;
      maplibre.setWorkerUrl("/vendor/maplibre-gl-worker.mjs");

      map = new maplibre.Map({ container: containerRef.current, style: BASE_STYLE, center: [-47, -18.9], zoom: 11 });
      mapRef.current = map;
      map.addControl(new maplibre.NavigationControl({ showCompass: false }), "top-right");
      map.addControl(new maplibre.ScaleControl({ unit: "metric" }), "bottom-right");

      map.on("load", () => {
        if (!map) return;
        map.addSource("alerts", { type: "geojson", data: alerts });
        map.addSource("plots", { type: "geojson", data: plots, promoteId: "external_id" });

        map.addLayer({
          id: "alerts-fill",
          type: "fill",
          source: "alerts",
          paint: {
            "fill-color": ["case", ["get", "after_cutoff"], ALERT_AFTER, ALERT_BEFORE],
            "fill-opacity": ["case", ["get", "after_cutoff"], 0.55, 0.3],
          },
        });
        map.addLayer({
          id: "plots-fill",
          type: "fill",
          source: "plots",
          paint: {
            "fill-color": statusColor as never,
            "fill-opacity": ["case", ["boolean", ["feature-state", "selected"], false], 0.4, 0.18],
          },
        });
        map.addLayer({
          id: "plots-line",
          type: "line",
          source: "plots",
          paint: {
            "line-color": statusColor as never,
            "line-width": ["case", ["boolean", ["feature-state", "selected"], false], 4, 2],
          },
        });

        const bbox = bboxOf(plots);
        if (bbox) map.fitBounds(bbox, { padding: 40, duration: 0 });

        const popup = new maplibre.Popup({ closeButton: true, maxWidth: "260px" });
        map.on("click", "plots-fill", (e) => {
          const feature = e.features?.[0];
          if (!feature || !map) return;
          onSelectRef.current(String(feature.properties.external_id));
          popup.setLngLat(e.lngLat).setDOMContent(popupContent(feature.properties)).addTo(map);
        });
        map.on("mouseenter", "plots-fill", () => map && (map.getCanvas().style.cursor = "pointer"));
        map.on("mouseleave", "plots-fill", () => map && (map.getCanvas().style.cursor = ""));

        setReady(true);
      });
    })();

    return () => {
      cancelled = true;
      map?.remove();
      mapRef.current = null;
    };
    // Data is fixed for the lifetime of the page; the map is created once.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Status filter chips → layer filters.
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    const filter = ["in", ["get", "status"], ["literal", visibleStatuses]] as never;
    map.setFilter("plots-fill", filter);
    map.setFilter("plots-line", filter);
  }, [ready, visibleStatuses]);

  // Selection (from the table or the map) → highlight and zoom.
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    if (selectedRef.current) map.setFeatureState({ source: "plots", id: selectedRef.current }, { selected: false });
    selectedRef.current = selectedId;
    if (!selectedId) return;
    map.setFeatureState({ source: "plots", id: selectedId }, { selected: true });
    const feature = plots.features.find((f: Feature) => f.properties?.external_id === selectedId);
    const bbox = feature && bboxOf(feature);
    if (bbox) map.fitBounds(bbox, { padding: 120, maxZoom: 15, duration: 600 });
  }, [ready, selectedId, plots]);

  // Basemap toggle.
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    map.setLayoutProperty("satellite", "visibility", basemap === "satellite" ? "visible" : "none");
    map.setLayoutProperty("streets", "visibility", basemap === "streets" ? "visible" : "none");
  }, [ready, basemap]);

  return (
    <div className="card map-card">
      <div className="map-toolbar" role="group" aria-label="Basemap">
        {(["satellite", "streets"] as Basemap[]).map((b) => (
          <button key={b} className="chip map-chip" aria-pressed={basemap === b} onClick={() => setBasemap(b)}>
            {b === "satellite" ? "Satellite" : "Streets"}
          </button>
        ))}
      </div>
      <div ref={containerRef} className="map" role="region" aria-label="Map of analysed plots" />
      <div className="legend" aria-label="Legend">
        {(["FLAGGED", "REVIEW", "CLEAR"] as PlotStatus[]).map((s) => (
          <span key={s}>
            <i className="swatch" style={{ "--c": STATUS[s].color } as CSSProperties} /> {STATUS[s].label} plot
          </span>
        ))}
        <span>
          <i className="swatch alert" style={{ "--c": ALERT_AFTER } as CSSProperties} /> Deforestation after cut-off
        </span>
        <span>
          <i className="swatch alert" style={{ "--c": ALERT_BEFORE } as CSSProperties} /> Deforestation before cut-off
        </span>
      </div>
    </div>
  );
}
