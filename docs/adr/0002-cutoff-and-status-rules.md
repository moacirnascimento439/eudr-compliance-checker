# ADR 0002: Cut-off date and status rules

**Status:** accepted

## Context

The EUDR treats land as non-compliant if it was deforested after **31 December 2020**. Public monitoring data, however, does not always give an exact clearing date, and different datasets do not line up perfectly at plot boundaries.

## Decisions

### 1. Cut-off comparison

An alert counts when `detected_on > 2020-12-31`. The cut-off is configurable (`EUDR_CUTOFF_DATE`) and stored on every analysis.

### 2. Yearly datasets

Some products only state "detected in year N". The loader maps year N to **1 January of year N**:

- year ≤ 2020 → on or before the cut-off → ignored
- year ≥ 2021 → after the cut-off → counted

For datasets whose "year" spans two calendar years (for example, a monitoring year that starts in August), this is deliberately conservative. Some clearing from late 2020 may be counted, and the worst outcome is a plot sent for review, not a missed one. False negatives are the expensive error in due diligence.

### 3. Three statuses instead of pass/fail

| Status | Rule |
|---|---|
| `CLEAR` | overlap = 0 |
| `REVIEW` | 0 < overlap ≤ tolerance (default 0.1 ha) |
| `FLAGGED` | overlap > tolerance |

Small slivers usually come from boundary mismatch between a farm registry polygon and a satellite-derived alert. Hiding them would be unsafe, but flagging them as violations would bury analysts in noise. `REVIEW` sends them to a human.

## Consequences

- The tool never says "compliant", only that nothing was found in the loaded data.
- Tolerance and cut-off live in configuration and are recorded per analysis, so a result can always be explained later.
