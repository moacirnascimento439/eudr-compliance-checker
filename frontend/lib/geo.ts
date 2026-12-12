import type { GeoJSON } from "geojson";

export type BBox = [number, number, number, number]; // [west, south, east, north]

/** Bounding box of any GeoJSON geometry, feature or collection. */
export function bboxOf(input: GeoJSON): BBox | null {
  let w = Infinity, s = Infinity, e = -Infinity, n = -Infinity;

  const visit = (coords: unknown): void => {
    if (!Array.isArray(coords)) return;
    if (typeof coords[0] === "number") {
      const [x, y] = coords as number[];
      w = Math.min(w, x); s = Math.min(s, y); e = Math.max(e, x); n = Math.max(n, y);
      return;
    }
    coords.forEach(visit);
  };

  const walk = (g: GeoJSON | null): void => {
    if (!g) return;
    if (g.type === "FeatureCollection") g.features.forEach(walk);
    else if (g.type === "Feature") walk(g.geometry);
    else if (g.type === "GeometryCollection") g.geometries.forEach(walk);
    else visit(g.coordinates);
  };

  walk(input);
  return Number.isFinite(w) ? [w, s, e, n] : null;
}
