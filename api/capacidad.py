from collections.abc import Iterator
from threading import BoundedSemaphore

from fastapi import HTTPException

# Una réplica y un worker. No retener conexiones de base esperando al solver.
_cupo = BoundedSemaphore(1)


def turno_solver() -> Iterator[None]:
    if not _cupo.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Ya hay una optimización en curso. Volvé a intentar en unos segundos.",
            headers={"Retry-After": "6"},
        )
    try:
        yield
    finally:
        _cupo.release()
