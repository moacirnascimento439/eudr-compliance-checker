"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { ApiError, createAnalysis } from "@/lib/api";

export function UploadCard() {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function submit(blob: Blob, filename: string, analysisName?: string) {
    setBusy(true);
    setError(null);
    try {
      const result = await createAnalysis(blob, filename, analysisName || undefined);
      router.push(`/analyses/${result.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err : new ApiError("Unexpected error", 0));
      setBusy(false);
    }
  }

  async function useSample() {
    const response = await fetch("/sample/supplier_plots.geojson");
    await submit(await response.blob(), "supplier_plots.geojson", "Sample: Demo Coffee Co-op");
  }

  function pick(files: FileList | null) {
    const chosen = files?.[0];
    if (chosen) {
      setFile(chosen);
      setError(null);
      if (!name) setName(chosen.name.replace(/\.(geo)?json$/i, ""));
    }
  }

  return (
    <section className="card" aria-labelledby="upload-title">
      <h2 id="upload-title">New analysis</h2>

      <div
        className={`dropzone${dragging ? " drag" : ""}`}
        role="button"
        tabIndex={0}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          pick(e.dataTransfer.files);
        }}
      >
        <strong>{file ? file.name : "Drop a GeoJSON file of supplier plots"}</strong>
        <span className="muted small">
          {file ? `${(file.size / 1024).toFixed(1)} KB · click to change` : "or click to browse · Polygon / MultiPolygon, WGS 84"}
        </span>
        <input
          ref={inputRef}
          type="file"
          accept=".geojson,.json,application/geo+json,application/json"
          hidden
          onChange={(e) => pick(e.target.files)}
        />
      </div>

      <label className="field">
        Analysis name
        <input
          className="input"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. Q4 coffee suppliers"
          maxLength={120}
        />
      </label>

      <div className="actions">
        <button className="btn" disabled={!file || busy} onClick={() => file && submit(file, file.name, name)}>
          {busy ? "Analysing…" : "Run analysis"}
        </button>
        <button className="btn secondary" disabled={busy} onClick={useSample}>
          Try with sample data
        </button>
      </div>

      {error && (
        <div className="error-box" role="alert">
          <strong>{error.message}</strong>
          {error.errors.length > 0 && (
            <ul>
              {error.errors.slice(0, 10).map((msg) => (
                <li key={msg}>{msg}</li>
              ))}
              {error.errors.length > 10 && <li>…and {error.errors.length - 10} more</li>}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
