from fastapi import APIRouter, status
from app.core.exceptions import CustomException

from app.schemas.user import (
    UserCreateRequest,
    UserCreateResponse,
    UserResponse,
)


router = APIRouter(
    prefix="/users",
    tags=["users"],
)


@router.get("/{user_id}")
async def get_user(user_id: int, detail: bool = False) -> UserResponse:
    if user_id != 1:
        raise CustomException(
            message=f"User {user_id} not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return UserResponse(user_id=user_id, detail=detail)


@router.post("", status_code=201)
async def create_user(user: UserCreateRequest) -> UserCreateResponse:
    return UserCreateResponse(
        user_id=1,
        username=user.username,
        age=user.age,
        is_active=user.is_active,
    )