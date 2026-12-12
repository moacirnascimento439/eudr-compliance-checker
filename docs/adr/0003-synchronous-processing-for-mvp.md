# ADR 0003: Synchronous processing for the MVP

**Status:** accepted (to be revisited)

## Context

An analysis could run inside the HTTP request or in a background worker fed by a queue.

## Decision

Run it synchronously in the request for now. Uploads are capped (`MAX_FEATURES=5000`, `MAX_UPLOAD_MB=20`). The endpoint is a regular `def`, so FastAPI runs it in its thread pool and the blocking database call does not stall the event loop.

## Why

The benchmark shows 5,000 plots against 100,000 alerts finishing in about 2.3 s on 2 vCPU. That is acceptable for a request/response cycle, and a queue would add infrastructure (broker, worker, job status) before there is a need for it.

## When to revisit

- Real reference data (complex polygons, national coverage) pushes analysis time beyond a few seconds.
- Uploads larger than the current caps are required.

The planned design is `POST /analyses` → `202 Accepted` with a job id, a worker that runs the same `run_analysis` function, and `GET /analyses/{id}` exposing `status: queued | running | done | failed`. `run_analysis` is already isolated from the HTTP layer to make that move cheap.
