from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

PlotStatus = Literal["CLEAR", "REVIEW", "FLAGGED"]


class PlotResult(BaseModel):
    external_id: str
    status: PlotStatus
    area_ha: float
    overlap_ha: float
    overlap_pct: float
    alerts_count: int
    first_alert_on: date | None


class Totals(BaseModel):
    plots: int
    clear: int
    review: int
    flagged: int
    total_area_ha: float
    total_overlap_ha: float


class AnalysisSummary(BaseModel):
    id: UUID
    name: str
    cutoff_date: date
    tolerance_ha: float
    created_at: datetime
    totals: Totals
    plots: list[PlotResult]
    warnings: list[str] = []


class AnalysisListItem(BaseModel):
    id: UUID
    name: str
    created_at: datetime
    plots: int
    flagged: int
    review: int


class UploadError(BaseModel):
    detail: str
    errors: list[str]


class DatasetSource(BaseModel):
    source: str
    alerts: int
    first_detected_on: date
    last_detected_on: date


class DatasetSummary(BaseModel):
    sources: list[DatasetSource]
