import type { PlotStatus } from "./api";

// Single source of truth for status colours, used by badges, table and map layers.
export const STATUS: Record<PlotStatus, { label: string; color: string; hint: string }> = {
  FLAGGED: {
    label: "Flagged",
    color: "#c2410c",
    hint: "Deforestation after the cut-off above the tolerance",
  },
  REVIEW: {
    label: "Review",
    color: "#ca8a04",
    hint: "Small overlap, usually boundary noise. Check the imagery.",
  },
  CLEAR: {
    label: "Clear",
    color: "#15803d",
    hint: "Nothing found in the loaded deforestation data",
  },
};

export const STATUS_ORDER: PlotStatus[] = ["FLAGGED", "REVIEW", "CLEAR"];

export const formatHa = (value: number) =>
  `${value.toLocaleString("en-US", { maximumFractionDigits: value < 1 ? 2 : 1 })} ha`;

export const formatDate = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });

export const formatPct = (value: number) => (value > 0 && value < 0.1 ? "<0.1%" : `${value.toFixed(1)}%`);
