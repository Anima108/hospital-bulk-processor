from fastapi import APIRouter, File, HTTPException, UploadFile

from app.models.schemas import BatchStatus, BulkResponse, ValidationResponse
from app.services.batch_processor import process_bulk
from app.services.csv_parser import parse_and_validate
from app.store.batch_store import get_batch

router = APIRouter(prefix="/hospitals", tags=["Bulk Operations"])


@router.post(
    "/bulk",
    response_model=BulkResponse,
    summary="Bulk create hospitals from CSV",
    description=(
        "Upload a CSV file with columns: name, address, phone (optional). "
        "Max 20 hospitals per upload. All hospitals are created concurrently "
        "and activated as a batch on success."
    ),
)
async def bulk_create(file: UploadFile = File(...)) -> BulkResponse:
    # Validate file type
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")

    content = await file.read()

    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    rows, validation = parse_and_validate(content)

    if not validation.valid:
        raise HTTPException(
            status_code=422,
            detail={"message": "CSV validation failed", "errors": validation.errors},
        )

    return await process_bulk(rows)


@router.post(
    "/bulk/validate",
    response_model=ValidationResponse,
    summary="Validate a CSV file without processing",
    description="Checks CSV format, required columns, and row count. Does not create any hospitals.",
)
async def validate_csv(file: UploadFile = File(...)) -> ValidationResponse:
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted")

    content = await file.read()
    _, validation = parse_and_validate(content)
    return validation


@router.get(
    "/bulk/{batch_id}/status",
    response_model=BatchStatus,
    summary="Poll processing status of a batch",
    description="Returns real-time progress of an in-flight or completed bulk operation.",
)
async def batch_status(batch_id: str) -> BatchStatus:
    batch = get_batch(batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail=f"Batch '{batch_id}' not found")

    return BatchStatus(
        batch_id=batch_id,
        status=batch["status"],
        processed=batch["processed"],
        total=batch["total"],
        failed=batch["failed"],
    )
