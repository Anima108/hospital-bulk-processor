from pydantic import BaseModel
from typing import List, Optional


class HospitalRow(BaseModel):
    name: str
    address: str
    phone: Optional[str] = None


class HospitalResult(BaseModel):
    row: int
    hospital_id: Optional[int] = None
    name: str
    status: str  # "created_and_activated" | "failed"
    error: Optional[str] = None


class BulkResponse(BaseModel):
    batch_id: str
    total_hospitals: int
    processed_hospitals: int
    failed_hospitals: int
    processing_time_seconds: float
    batch_activated: bool
    hospitals: List[HospitalResult]


class BatchStatus(BaseModel):
    batch_id: str
    status: str  # "processing" | "completed" | "failed"
    processed: int
    total: int
    failed: int


class ValidationResponse(BaseModel):
    valid: bool
    row_count: int
    errors: List[str]
