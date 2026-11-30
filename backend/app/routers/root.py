from fastapi import APIRouter

from app.schemas.common import RootResponse


router = APIRouter(tags=["root"])


@router.get("/")
async def root() -> RootResponse:
    return RootResponse(message="FastapiAdmin Learning API")