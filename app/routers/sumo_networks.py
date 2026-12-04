"""Upload the SUMO networks (.net.xml) that scenarios refer to by hash in
settings.sumo.network."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from app.auth import require_roles
from app.dependencies import get_sumo_network_service
from app.rate_limit import limiter
from app.services.sumo_network_service import (
    MAX_NETWORK_BYTES,
    InvalidSumoNetworkError,
    SumoNetworkService,
)

router = APIRouter(tags=["configs"])
NetworkService = Annotated[SumoNetworkService, Depends(get_sumo_network_service)]


class SumoNetworkUploadResponse(BaseModel):
    sha256: str


@router.post(
    "/v1/sumo-networks",
    response_model=SumoNetworkUploadResponse,
    dependencies=[Depends(require_roles("admin", "operator"))],
)
@limiter.limit("10/minute")
async def upload_sumo_network(request: Request, service: NetworkService):
    """The body is the .net.xml itself; the same file always gets the same hash."""
    body = await _read_limited(request)
    try:
        # Parsing a large network must not block the event loop.
        sha256 = await run_in_threadpool(service.upload, body)
    except InvalidSumoNetworkError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return SumoNetworkUploadResponse(sha256=sha256)


async def _read_limited(request: Request) -> bytes:
    """The body, refused as soon as it passes the limit (chunked uploads too)."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_NETWORK_BYTES:
        raise HTTPException(status_code=413, detail="The network is larger than 50 MB")
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_NETWORK_BYTES:
            raise HTTPException(
                status_code=413, detail="The network is larger than 50 MB"
            )
    return bytes(body)
