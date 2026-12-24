import mimetypes

import obstore
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from obstore.exceptions import NotModifiedError

from app.storage import get_store

router = APIRouter(tags=["assets"])


@router.get("/assets/{path:path}")
def get_asset(request: Request, path: str):
    etag = request.headers.get("if-none-match")
    try:
        result = obstore.get(
            get_store(),
            f"assets/{path}",
            options={"if_none_match": etag} if etag else None,
        )
    except NotModifiedError:
        return Response(
            status_code=304, headers={"ETag": etag, "Cache-Control": "no-cache"}
        )
    except (FileNotFoundError, ValueError):
        raise HTTPException(status_code=404, detail="Asset not found")
    content_type, _ = mimetypes.guess_type(path)
    return StreamingResponse(
        result,
        media_type=content_type or "application/octet-stream",
        headers={
            "ETag": result.meta["e_tag"],
            "Cache-Control": "no-cache",
            "Content-Length": str(result.meta["size"]),
        },
    )
