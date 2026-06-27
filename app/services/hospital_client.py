import httpx
import os
from typing import Optional

BASE_URL = os.getenv("HOSPITAL_API_BASE_URL", "https://hospital-directory.onrender.com")
TIMEOUT = float(os.getenv("HTTP_TIMEOUT_SECONDS", "30"))


async def create_hospital(
    client: httpx.AsyncClient,
    name: str,
    address: str,
    batch_id: str,
    phone: Optional[str] = None,
) -> dict:
    """
    POST /hospitals/ with batch_id.
    Hospital will be created as inactive by the upstream API.
    Raises httpx.HTTPStatusError on non-2xx responses.
    """
    payload = {
        "name": name,
        "address": address,
        "creation_batch_id": batch_id,
    }
    if phone:
        payload["phone"] = phone

    response = await client.post(f"{BASE_URL}/hospitals/", json=payload)
    response.raise_for_status()
    return response.json()


async def activate_batch(client: httpx.AsyncClient, batch_id: str) -> bool:
    """
    PATCH /hospitals/batch/{batch_id}/activate
    Makes all hospitals in the batch active simultaneously.
    Returns True on success.
    """
    response = await client.patch(f"{BASE_URL}/hospitals/batch/{batch_id}/activate")
    return response.is_success


async def get_batch_hospitals(client: httpx.AsyncClient, batch_id: str) -> list:
    """
    GET /hospitals/batch/{batch_id}
    Fetches all hospitals belonging to this batch.
    """
    response = await client.get(f"{BASE_URL}/hospitals/batch/{batch_id}")
    response.raise_for_status()
    return response.json()


def make_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(TIMEOUT),
        headers={"Content-Type": "application/json"},
    )
