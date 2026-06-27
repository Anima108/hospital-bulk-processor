import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from app.main import app
import io

client = TestClient(app)

GOOD_CSV = b"name,address,phone\nGeneral Hospital,123 Main St,555-1234\nCity Clinic,456 Oak Ave,\n"

MOCK_HOSPITAL_RESPONSE = {"id": 101, "name": "General Hospital", "active": False}
MOCK_HOSPITAL_RESPONSE_2 = {"id": 102, "name": "City Clinic", "active": False}


def make_csv_file(content: bytes, filename: str = "test.csv"):
    return ("file", (filename, io.BytesIO(content), "text/csv"))


# --- /hospitals/bulk/validate ---

def test_validate_valid_csv():
    response = client.post(
        "/hospitals/bulk/validate",
        files=[make_csv_file(GOOD_CSV)],
    )
    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is True
    assert body["row_count"] == 2
    assert body["errors"] == []


def test_validate_missing_column():
    bad_csv = b"name,phone\nGeneral Hospital,555-1234\n"
    response = client.post(
        "/hospitals/bulk/validate",
        files=[make_csv_file(bad_csv)],
    )
    assert response.status_code == 200
    body = response.json()
    assert body["valid"] is False
    assert len(body["errors"]) > 0


def test_validate_wrong_file_type():
    response = client.post(
        "/hospitals/bulk/validate",
        files=[make_csv_file(GOOD_CSV, filename="test.txt")],
    )
    assert response.status_code == 400


# --- /hospitals/bulk ---

@patch("app.services.hospital_client.create_hospital", new_callable=AsyncMock)
@patch("app.services.hospital_client.activate_batch", new_callable=AsyncMock)
def test_bulk_create_success(mock_activate, mock_create):
    mock_create.side_effect = [MOCK_HOSPITAL_RESPONSE, MOCK_HOSPITAL_RESPONSE_2]
    mock_activate.return_value = True

    response = client.post(
        "/hospitals/bulk",
        files=[make_csv_file(GOOD_CSV)],
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total_hospitals"] == 2
    assert body["processed_hospitals"] == 2
    assert body["failed_hospitals"] == 0
    assert body["batch_activated"] is True
    assert all(h["status"] == "created_and_activated" for h in body["hospitals"])
    assert "batch_id" in body


@patch("app.services.hospital_client.create_hospital", new_callable=AsyncMock)
@patch("app.services.hospital_client.activate_batch", new_callable=AsyncMock)
def test_bulk_create_partial_failure(mock_activate, mock_create):
    mock_create.side_effect = [MOCK_HOSPITAL_RESPONSE, Exception("Upstream error")]
    mock_activate.return_value = True

    response = client.post(
        "/hospitals/bulk",
        files=[make_csv_file(GOOD_CSV)],
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total_hospitals"] == 2
    assert body["processed_hospitals"] == 1
    assert body["failed_hospitals"] == 1
    assert body["batch_activated"] is False
    mock_activate.assert_not_called()

    statuses = {h["name"]: h["status"] for h in body["hospitals"]}
    assert statuses["General Hospital"] == "created"
    assert statuses["City Clinic"] == "failed"

    batch_id = body["batch_id"]
    status_response = client.get(f"/hospitals/bulk/{batch_id}/status")
    assert status_response.json()["status"] == "failed"


def test_bulk_create_invalid_csv():
    bad_csv = b"wrong,columns\nfoo,bar\n"
    response = client.post(
        "/hospitals/bulk",
        files=[make_csv_file(bad_csv)],
    )
    assert response.status_code == 422


def test_bulk_create_exceeds_limit():
    header = "name,address,phone\n"
    rows = "".join(f"Hospital {i},Address {i},\n" for i in range(21))
    big_csv = (header + rows).encode()
    response = client.post(
        "/hospitals/bulk",
        files=[make_csv_file(big_csv)],
    )
    assert response.status_code == 422


# --- /hospitals/bulk/{batch_id}/status ---

@patch("app.services.hospital_client.create_hospital", new_callable=AsyncMock)
@patch("app.services.hospital_client.activate_batch", new_callable=AsyncMock)
def test_batch_status_after_completion(mock_activate, mock_create):
    mock_create.return_value = MOCK_HOSPITAL_RESPONSE
    mock_activate.return_value = True

    single_csv = b"name,address,phone\nGeneral Hospital,123 Main St,555-1234\n"
    bulk_response = client.post(
        "/hospitals/bulk",
        files=[make_csv_file(single_csv)],
    ).json()

    batch_id = bulk_response["batch_id"]
    status_response = client.get(f"/hospitals/bulk/{batch_id}/status")
    assert status_response.status_code == 200
    body = status_response.json()
    assert body["batch_id"] == batch_id
    assert body["status"] == "completed"


def test_batch_status_not_found():
    response = client.get("/hospitals/bulk/nonexistent-id/status")
    assert response.status_code == 404
