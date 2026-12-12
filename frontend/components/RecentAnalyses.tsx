"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { type AnalysisListItem, listAnalyses } from "@/lib/api";
import { formatDate } from "@/lib/status";

export function RecentAnalyses() {
  const [items, setItems] = useState<AnalysisListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listAnalyses(10)
      .then(setItems)
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <section className="card" aria-labelledby="recent-title">
      <h2 id="recent-title">Recent analyses</h2>
      {error && <p className="empty">{error}</p>}
      {!error && items === null && <p className="empty">Loading…</p>}
      {items?.length === 0 && <p className="empty">No analyses yet. Upload a file or try the sample data.</p>}
      {items && items.length > 0 && (
        <div className="table-scroll">
        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Date</th>
              <th className="num">Plots</th>
              <th className="num">Flagged</th>
              <th className="num">Review</th>
            </tr>
          </thead>
          <tbody>
            {items.map((a) => (
              <tr key={a.id}>
                <td>
                  <Link href={`/analyses/${a.id}`}>{a.name}</Link>
                </td>
                <td className="muted">{formatDate(a.created_at)}</td>
                <td className="num tabular">{a.plots}</td>
                <td className="num tabular">{a.flagged}</td>
                <td className="num tabular">{a.review}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      )}
    </section>
  );
}
