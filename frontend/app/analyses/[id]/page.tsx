"use client";

import type { FeatureCollection } from "geojson";
import Link from "next/link";
import { useParams } from "next/navigation";
import { type CSSProperties, useCallback, useEffect, useMemo, useState } from "react";
import { PlotsTable } from "@/components/PlotsTable";
import { ResultsMap } from "@/components/ResultsMap";
import {
  type AnalysisSummary,
  getAlertsGeoJSON,
  getAnalysis,
  getPlotsGeoJSON,
  type PlotStatus,
  plotsDownloadUrl,
} from "@/lib/api";
import { formatDate, formatHa, STATUS, STATUS_ORDER } from "@/lib/status";

interface PageData {
  summary: AnalysisSummary;
  plots: FeatureCollection;
  alerts: FeatureCollection;
}

export default function AnalysisPage() {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<PageData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [visible, setVisible] = useState<PlotStatus[]>(STATUS_ORDER);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([getAnalysis(id), getPlotsGeoJSON(id), getAlertsGeoJSON(id)])
      .then(([summary, plots, alerts]) => setData({ summary, plots, alerts }))
      .catch((err: Error) => setError(err.message));
  }, [id]);

  const filteredPlots = useMemo(
    () => data?.summary.plots.filter((p) => visible.includes(p.status)) ?? [],
    [data, visible],
  );

  const toggle = (status: PlotStatus) =>
    setVisible((current) => (current.includes(status) ? current.filter((s) => s !== status) : [...current, status]));

  const select = useCallback((plotId: string | null) => setSelectedId(plotId), []);

  if (error) {
    return (
      <div className="card">
        <p className="error-box">{error}</p>
        <div className="actions">
          <Link className="btn secondary" href="/">
            ← Back
          </Link>
        </div>
      </div>
    );
  }
  if (!data) return <p className="empty">Loading analysis…</p>;

  const { summary } = data;
  const t = summary.totals;
  const tiles: { label: string; value: string; color?: string }[] = [
    { label: "Plots", value: String(t.plots) },
    { label: STATUS.FLAGGED.label, value: String(t.flagged), color: STATUS.FLAGGED.color },
    { label: STATUS.REVIEW.label, value: String(t.review), color: STATUS.REVIEW.color },
    { label: STATUS.CLEAR.label, value: String(t.clear), color: STATUS.CLEAR.color },
    { label: "Affected area", value: formatHa(t.total_overlap_ha) },
  ];

  return (
    <>
      <div className="result-head">
        <div>
          <Link href="/" className="muted small">
            ← All analyses
          </Link>
          <h1>{summary.name}</h1>
          <p className="muted small">
            {formatDate(summary.created_at)} · cut-off {summary.cutoff_date} · review tolerance {summary.tolerance_ha} ha
            · {formatHa(t.total_area_ha)} analysed
          </p>
        </div>
        <a className="btn secondary" href={plotsDownloadUrl(summary.id)} download={`${summary.name}.geojson`}>
          Download GeoJSON
        </a>
      </div>

      <div className="tiles">
        {tiles.map((tile) => (
          <div key={tile.label} className="card tile" style={{ "--c": tile.color } as CSSProperties}>
            <div className="label">{tile.label}</div>
            <div className="value tabular">{tile.value}</div>
            <div className="bar" />
          </div>
        ))}
      </div>

      {summary.warnings?.length > 0 && (
        <div className="warn-box" role="status">
          {summary.warnings.map((w) => (
            <div key={w}>{w}</div>
          ))}
        </div>
      )}

      <div className="results-grid">
        <ResultsMap
          plots={data.plots}
          alerts={data.alerts}
          visibleStatuses={visible}
          selectedId={selectedId}
          onSelect={select}
        />
        <section className="card" aria-labelledby="plots-title">
          <h2 id="plots-title">Plots</h2>
          <div className="chips" role="group" aria-label="Filter by status">
            {STATUS_ORDER.map((s) => (
              <button key={s} className="chip" aria-pressed={visible.includes(s)} onClick={() => toggle(s)}>
                {STATUS[s].label} ({t[s.toLowerCase() as "flagged" | "review" | "clear"]})
              </button>
            ))}
          </div>
          <PlotsTable plots={filteredPlots} selectedId={selectedId} onSelect={select} />
        </section>
      </div>
    </>
  );
}
