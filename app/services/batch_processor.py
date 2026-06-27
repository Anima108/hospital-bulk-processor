import asyncio
import time
import uuid
from typing import List

from app.models.schemas import BulkResponse, HospitalResult, HospitalRow
from app.services import hospital_client
from app.store import batch_store


async def process_bulk(rows: List[HospitalRow]) -> BulkResponse:
    """
    Core bulk processing workflow:
    1. Generate a unique batch_id
    2. Concurrently POST each hospital to the upstream API
    3. Activate the batch once all creations complete
    4. Return comprehensive results
    """
    batch_id = str(uuid.uuid4())
    start_time = time.monotonic()

    batch_store.init_batch(batch_id, total=len(rows))

    results: List[HospitalResult] = []
    successful: List[HospitalResult] = []
    failed_results: List[HospitalResult] = []
    activated = False

    async with hospital_client.make_client() as client:
        # Fire all hospital creation requests concurrently
        tasks = [
            _create_one(client, row, idx + 1, batch_id)
            for idx, row in enumerate(rows)
        ]
        results = await asyncio.gather(*tasks)

        successful = [r for r in results if r.status != "failed"]
        failed_results = [r for r in results if r.status == "failed"]

        # Activate only when every hospital was created successfully
        if successful and not failed_results:
            activated = await hospital_client.activate_batch(client, batch_id)
            if activated:
                for r in results:
                    r.status = "created_and_activated"

    if failed_results:
        batch_store.fail_batch(batch_id)
    else:
        batch_store.complete_batch(batch_id)
    elapsed = round(time.monotonic() - start_time, 2)

    return BulkResponse(
        batch_id=batch_id,
        total_hospitals=len(rows),
        processed_hospitals=len(successful),
        failed_hospitals=len(failed_results),
        processing_time_seconds=elapsed,
        batch_activated=activated,
        hospitals=results,
    )


async def _create_one(
    client,
    row: HospitalRow,
    row_num: int,
    batch_id: str,
) -> HospitalResult:
    """
    Creates a single hospital via the upstream API.
    Returns a HospitalResult regardless of success or failure —
    never raises, so asyncio.gather can collect all outcomes.
    """
    try:
        data = await hospital_client.create_hospital(
            client=client,
            name=row.name,
            address=row.address,
            batch_id=batch_id,
            phone=row.phone,
        )
        batch_store.increment_processed(batch_id)
        return HospitalResult(
            row=row_num,
            hospital_id=data.get("id"),
            name=row.name,
            status="created",
        )
    except Exception as exc:
        batch_store.increment_failed(batch_id)
        return HospitalResult(
            row=row_num,
            hospital_id=None,
            name=row.name,
            status="failed",
            error=str(exc),
        )
