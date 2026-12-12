// MapLibre locates its Web Worker relative to its own bundle file. After Next.js bundles
// the library that path no longer exists, so the worker is served as a static file instead
// and registered with setWorkerUrl() (see components/ResultsMap.tsx).
import { copyFileSync, mkdirSync } from "node:fs";

mkdirSync("public/vendor", { recursive: true });
copyFileSync("node_modules/maplibre-gl/dist/maplibre-gl-worker.mjs", "public/vendor/maplibre-gl-worker.mjs");
console.log("Copied maplibre-gl-worker.mjs to public/vendor/");
