from pydantic import BaseModel, Field


class UserResponse(BaseModel):
    user_id: int
    detail: bool


class UserCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=20)
    age: int = Field(ge=18, le=120)
    is_active: bool = True


class UserCreateResponse(BaseModel):
    user_id: int
    username: str
    age: int
    is_active: bool