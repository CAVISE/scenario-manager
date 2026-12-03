"""Upload and download the SUMO networks (.net.xml) that scenarios refer to.

A scenario refers to an upload by hash in settings.sumo.network.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from app.auth import require_roles
from app.dependencies import get_sumo_network_service
from app.rate_limit import limiter
from app.services.sumo_network_service import (
    MAX_NETWORK_BYTES,
    InvalidSumoNetworkError,
    SumoNetworkNotFoundError,
    SumoNetworkService,
)

router = APIRouter(tags=["configs"])
NetworkService = Annotated[SumoNetworkService, Depends(get_sumo_network_service)]
Sha256 = Annotated[str, Path(pattern=r"^[0-9a-f]{64}$")]


class SumoNetworkUploadResponse(BaseModel):
    sha256: str


@router.post(
    "/v1/sumo-networks",
    response_model=SumoNetworkUploadResponse,
    status_code=201,
    dependencies=[Depends(require_roles("admin", "operator"))],
)
@limiter.limit("10/minute")
async def upload_sumo_network(
    request: Request, response: Response, service: NetworkService
):
    """The body is the .net.xml itself. 201 for a new network, 200 when the
    same file was uploaded before."""
    body = await _read_limited(request)
    try:
        # Parsing a large network must not block the event loop.
        upload = await run_in_threadpool(service.upload, body)
    except InvalidSumoNetworkError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not upload.created:
        response.status_code = 200
    return SumoNetworkUploadResponse(sha256=upload.sha256)


@router.get(
    "/v1/sumo-networks/{sha256}",
    dependencies=[Depends(require_roles("admin", "operator", "viewer"))],
)
@limiter.limit("30/minute")
def download_sumo_network(request: Request, sha256: Sha256, service: NetworkService):
    etag = f'"{sha256}"'
    # A hash names one content forever.
    headers = {"ETag": etag, "Cache-Control": "private, max-age=31536000, immutable"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    try:
        content = service.download(sha256)
    except SumoNetworkNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    disposition = f'attachment; filename="{sha256[:12]}.net.xml"'
    return Response(
        content,
        media_type="application/xml",
        headers={**headers, "Content-Disposition": disposition},
    )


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
