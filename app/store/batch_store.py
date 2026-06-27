from typing import Dict, Any
import threading

# Thread-safe in-memory store for batch progress tracking
_store: Dict[str, Any] = {}
_lock = threading.Lock()


def init_batch(batch_id: str, total: int) -> None:
    with _lock:
        _store[batch_id] = {
            "status": "processing",
            "total": total,
            "processed": 0,
            "failed": 0,
        }


def increment_processed(batch_id: str) -> None:
    with _lock:
        if batch_id in _store:
            _store[batch_id]["processed"] += 1


def increment_failed(batch_id: str) -> None:
    with _lock:
        if batch_id in _store:
            _store[batch_id]["failed"] += 1


def complete_batch(batch_id: str) -> None:
    with _lock:
        if batch_id in _store:
            _store[batch_id]["status"] = "completed"


def fail_batch(batch_id: str) -> None:
    with _lock:
        if batch_id in _store:
            _store[batch_id]["status"] = "failed"


def get_batch(batch_id: str) -> Dict[str, Any] | None:
    with _lock:
        return _store.get(batch_id)
