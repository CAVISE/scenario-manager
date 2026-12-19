import mimetypes

import obstore
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import StreamingResponse

from app.storage import get_store

router = APIRouter(tags=["assets"])


@router.get("/assets/{path:path}")
def get_asset(request: Request, path: str):
    key = f"assets/{path}"
    try:
        meta = obstore.head(get_store(), key)
    except (FileNotFoundError, ValueError):
        raise HTTPException(status_code=404, detail="Asset not found")
    headers = {"ETag": meta["e_tag"], "Cache-Control": "no-cache"}
    if request.headers.get("if-none-match") == meta["e_tag"]:
        return Response(status_code=304, headers=headers)
    content_type, _ = mimetypes.guess_type(path)
    return StreamingResponse(
        obstore.get(get_store(), key),
        media_type=content_type or "application/octet-stream",
        headers={**headers, "Content-Length": str(meta["size"])},
    )
