import csv
import io
from typing import List, Tuple
from app.models.schemas import HospitalRow, ValidationResponse

REQUIRED_COLUMNS = {"name", "address"}
MAX_ROWS = 20


def parse_and_validate(content: bytes) -> Tuple[List[HospitalRow], ValidationResponse]:
    """
    Parse CSV bytes and return (rows, validation_result).
    rows will be empty if validation fails.
    """
    errors: List[str] = []
    rows: List[HospitalRow] = []

    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        return [], ValidationResponse(valid=False, row_count=0, errors=["File must be UTF-8 encoded"])

    reader = csv.DictReader(io.StringIO(text))

    # Validate headers
    if reader.fieldnames is None:
        return [], ValidationResponse(valid=False, row_count=0, errors=["CSV file is empty or has no headers"])

    headers = {h.strip().lower() for h in reader.fieldnames}
    missing = REQUIRED_COLUMNS - headers
    if missing:
        return [], ValidationResponse(
            valid=False,
            row_count=0,
            errors=[f"Missing required columns: {', '.join(sorted(missing))}"]
        )

    # Parse rows
    for i, raw_row in enumerate(reader, start=1):
        row = {k.strip().lower(): (v.strip() if v else "") for k, v in raw_row.items()}

        if not row.get("name"):
            errors.append(f"Row {i}: 'name' is required")
            continue
        if not row.get("address"):
            errors.append(f"Row {i}: 'address' is required")
            continue

        rows.append(HospitalRow(
            name=row["name"],
            address=row["address"],
            phone=row.get("phone") or None,
        ))

    row_count = len(rows)

    if row_count == 0 and not errors:
        errors.append("CSV file contains no data rows")

    if row_count > MAX_ROWS:
        errors.append(f"CSV exceeds maximum of {MAX_ROWS} hospitals (got {row_count})")
        rows = []  # reject entire file

    valid = len(errors) == 0
    return rows, ValidationResponse(valid=valid, row_count=row_count, errors=errors)
