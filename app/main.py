from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import bulk

app = FastAPI(
    title="Hospital Bulk Processing System",
    description=(
        "A bulk processing layer on top of the Paribus Hospital Directory API. "
        "Supports CSV uploads for concurrent hospital creation and batch activation."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(bulk.router)


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok"}
