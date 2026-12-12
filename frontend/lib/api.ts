// Typed client for the EUDR Compliance Checker API.
// The shapes mirror backend/app/schemas.py — keep them in sync.

import type { FeatureCollection } from "geojson";

// Requests go to the same-origin proxy in app/api/[...path]/route.ts.
export const API_URL = "/api";

export type PlotStatus = "CLEAR" | "REVIEW" | "FLAGGED";

export interface PlotResult {
  external_id: string;
  status: PlotStatus;
  area_ha: number;
  overlap_ha: number;
  overlap_pct: number;
  alerts_count: number;
  first_alert_on: string | null;
}

export interface AnalysisSummary {
  id: string;
  name: string;
  cutoff_date: string;
  tolerance_ha: number;
  created_at: string;
  totals: {
    plots: number;
    clear: number;
    review: number;
    flagged: number;
    total_area_ha: number;
    total_overlap_ha: number;
  };
  plots: PlotResult[];
  warnings: string[];
}

export interface AnalysisListItem {
  id: string;
  name: string;
  created_at: string;
  plots: number;
  flagged: number;
  review: number;
}

/** Thrown for any non-2xx answer; `errors` carries the API's validation messages. */
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public errors: string[] = [],
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new ApiError("Cannot reach the server. Is it running?", 0);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = typeof body.detail === "string" ? body.detail : `Request failed (${response.status})`;
    throw new ApiError(detail, response.status, Array.isArray(body.errors) ? body.errors : []);
  }
  return response.json() as Promise<T>;
}

export function createAnalysis(file: Blob, filename: string, name?: string) {
  const form = new FormData();
  form.append("file", file, filename);
  if (name) form.append("name", name);
  return request<AnalysisSummary>("/analyses", { method: "POST", body: form });
}

export const getAnalysis = (id: string) => request<AnalysisSummary>(`/analyses/${id}`);
export const listAnalyses = (limit = 10) => request<AnalysisListItem[]>(`/analyses?limit=${limit}`);
export const getPlotsGeoJSON = (id: string) =>
  request<FeatureCollection>(`/analyses/${id}/plots.geojson`);
export const getAlertsGeoJSON = (id: string) =>
  request<FeatureCollection>(`/analyses/${id}/alerts.geojson`);
export const plotsDownloadUrl = (id: string) => `${API_URL}/analyses/${id}/plots.geojson`;
