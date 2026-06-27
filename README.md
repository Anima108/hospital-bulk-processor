# Hospital Bulk Processing System

A FastAPI service that accepts CSV uploads and bulk-creates hospitals via the [Paribus Hospital Directory API](https://hospital-directory.onrender.com/docs). Hospitals are created concurrently under a shared batch ID and activated together once every row succeeds.

Built for the **Paribus Senior Python Developer Assignment**.

## Live deployment

> Replace this URL after deploying to Render (or your platform of choice).

| Resource | URL |
|----------|-----|
| **Bulk API** | `https://<your-app>.onrender.com` |
| **Swagger UI** | `https://<your-app>.onrender.com/docs` |
| **Upstream Hospital API** | https://hospital-directory.onrender.com/docs |

## Features

### Required

- **Bulk create** — `POST /hospitals/bulk` accepts a CSV file (`name`, `address`, `phone` optional)
- **Batch workflow** — generates a UUID, creates hospitals via upstream `POST /hospitals/`, then calls `PATCH /hospitals/batch/{batch_id}/activate` when all rows succeed
- **Comprehensive response** — batch ID, counts, timing, per-row status
- **Max 20 hospitals** per upload (assignment constraint)

### Bonus

- **CSV validation** — `POST /hospitals/bulk/validate` checks format without creating records
- **Progress polling** — `GET /hospitals/bulk/{batch_id}/status` for in-flight batch progress
- **Concurrent processing** — all upstream HTTP calls run in parallel via `asyncio`
- **Docker** — `Dockerfile` + `docker-compose.yml`
- **Tests** — unit tests for CSV parsing and API endpoints (mocked upstream)

## Architecture

```
Client CSV upload
       │
       ▼
┌──────────────────┐     validate      ┌─────────────┐
│  FastAPI Router  │ ────────────────► │  CSV Parser │
│  /hospitals/bulk │                   └─────────────┘
└────────┬─────────┘
         │
         ▼
┌──────────────────┐   concurrent POST   ┌─────────────────────────┐
│ Batch Processor  │ ──────────────────► │ Hospital Directory API  │
│  (asyncio)       │   PATCH activate    │ (onrender.com)          │
└────────┬─────────┘ ◄────────────────── └─────────────────────────┘
         │
         ▼
┌──────────────────┐
│  In-memory Store │  ← batch progress (polling)
└──────────────────┘
```

### Project layout

```
hospital-bulk-processor/
├── app/
│   ├── main.py                 # FastAPI app entry point
│   ├── routers/bulk.py         # HTTP endpoints
│   ├── services/
│   │   ├── batch_processor.py  # Orchestration logic
│   │   ├── csv_parser.py       # CSV validation & parsing
│   │   └── hospital_client.py  # Upstream API client
│   ├── store/batch_store.py    # In-memory progress tracking
│   └── models/schemas.py       # Pydantic models
├── tests/
├── sample_hospitals.csv
├── Dockerfile
├── docker-compose.yml
├── render.yaml
└── requirements.txt
```

## API reference

### `POST /hospitals/bulk`

Upload a CSV and process all hospitals.

**Request:** `multipart/form-data` with field `file` (`.csv`)

**CSV format:**

```csv
name,address,phone
General Hospital,123 Main St,555-1234
City Clinic,456 Oak Ave,
```

**Example (curl):**

```bash
curl -X POST "http://localhost:8000/hospitals/bulk" \
  -F "file=@sample_hospitals.csv"
```

**Success response (200):**

```json
{
  "batch_id": "550e8400-e29b-41d4-a716-446655440000",
  "total_hospitals": 3,
  "processed_hospitals": 3,
  "failed_hospitals": 0,
  "processing_time_seconds": 2.45,
  "batch_activated": true,
  "hospitals": [
    {
      "row": 1,
      "hospital_id": 101,
      "name": "General Hospital",
      "status": "created_and_activated",
      "error": null
    }
  ]
}
```

**Error responses:**

| Status | Cause |
|--------|-------|
| 400 | Not a `.csv` file, or empty upload |
| 422 | Validation failed (missing columns, >20 rows, bad rows) |
| 404 | Batch not found (status endpoint only) |

> **Activation rule:** the batch is activated only when **every** row is created successfully. If any row fails, created hospitals remain inactive upstream and `batch_activated` is `false`.

### `POST /hospitals/bulk/validate`

Validate CSV without calling the upstream API.

```bash
curl -X POST "http://localhost:8000/hospitals/bulk/validate" \
  -F "file=@sample_hospitals.csv"
```

```json
{
  "valid": true,
  "row_count": 3,
  "errors": []
}
```

### `GET /hospitals/bulk/{batch_id}/status`

Poll processing progress (useful for concurrent uploads or monitoring).

```json
{
  "batch_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "processing",
  "processed": 2,
  "total": 3,
  "failed": 0
}
```

Status values: `processing` → `completed` (all succeeded) or `failed` (one or more rows failed).

### `GET /health`

Liveness check for deployment platforms.

```json
{"status": "ok"}
```

## Local development

### Prerequisites

- Python 3.11+ (3.13 supported with current `requirements.txt`)
- pip

### Setup

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Open http://localhost:8000/docs for interactive API documentation.

### Run tests

```bash
pytest
```

### Docker

```bash
docker compose up --build
```

The API is available at http://localhost:8000.

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `HOSPITAL_API_BASE_URL` | `https://hospital-directory.onrender.com` | Upstream Hospital Directory API |
| `HTTP_TIMEOUT_SECONDS` | `30` | Timeout for upstream HTTP calls |

## Deploy to Render

1. Push this repository to GitHub/GitLab/Bitbucket.
2. Create a new **Web Service** on [Render](https://render.com).
3. Connect the repo and select **Docker** as the runtime (or use the included `render.yaml` Blueprint).
4. Set the health check path to `/health`.
5. Deploy. No extra environment variables are required unless you point to a different upstream API.

After deployment, update the **Live deployment** table at the top of this README with your public URL.

## Design decisions

| Decision | Rationale |
|----------|-----------|
| **Async + httpx** | Concurrent upstream calls minimize total processing time for up to 20 hospitals |
| **In-memory batch store** | Assignment allows in-memory persistence; sufficient for progress polling within a single instance |
| **Activate only on full success** | Matches assignment workflow: activation runs after all hospitals are created successfully |
| **Per-row error collection** | `asyncio.gather` with non-raising workers returns a full report even when some rows fail |
| **Separate validate endpoint** | Lets clients check CSV format before triggering upstream writes |

## Upstream API integration

This service integrates with the Hospital Directory API:

| Method | Endpoint | Usage |
|--------|----------|-------|
| `POST` | `/hospitals/` | Create each hospital with `creation_batch_id` |
| `PATCH` | `/hospitals/batch/{batch_id}/activate` | Activate entire batch after successful bulk create |
| `GET` | `/hospitals/batch/{batch_id}` | Available in client (not used in main flow) |
| `DELETE` | `/hospitals/batch/{batch_id}` | Available in client (not used in main flow) |

## License

Assignment submission — not licensed for redistribution.
