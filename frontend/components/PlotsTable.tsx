"use client";

import { useEffect, useRef } from "react";
import type { PlotResult } from "@/lib/api";
import { formatHa, formatPct } from "@/lib/status";
import { StatusBadge } from "./StatusBadge";

interface Props {
  plots: PlotResult[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export function PlotsTable({ plots, selectedId, onSelect }: Props) {
  const rowRefs = useRef(new Map<string, HTMLTableRowElement>());

  // When a plot is picked on the map, bring its row into view.
  useEffect(() => {
    if (selectedId) rowRefs.current.get(selectedId)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [selectedId]);

  if (plots.length === 0) return <p className="empty">No plots match the selected filters.</p>;

  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Plot</th>
            <th>Status</th>
            <th className="num">Area</th>
            <th className="num">Overlap</th>
            <th className="num">First alert</th>
          </tr>
        </thead>
        <tbody>
          {plots.map((p) => (
            <tr
              key={p.external_id}
              ref={(el) => {
                if (el) rowRefs.current.set(p.external_id, el);
                else rowRefs.current.delete(p.external_id);
              }}
              className={p.external_id === selectedId ? "selected" : undefined}
              tabIndex={0}
              aria-selected={p.external_id === selectedId}
              onClick={() => onSelect(p.external_id)}
              onKeyDown={(e) => e.key === "Enter" && onSelect(p.external_id)}
            >
              <td>{p.external_id}</td>
              <td>
                <StatusBadge status={p.status} />
              </td>
              <td className="num tabular">{formatHa(p.area_ha)}</td>
              <td className="num tabular">
                {p.overlap_ha > 0 ? `${formatHa(p.overlap_ha)} · ${formatPct(p.overlap_pct)}` : "—"}
              </td>
              <td className="num tabular muted">{p.first_alert_on ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
