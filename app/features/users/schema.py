from pydantic import BaseModel, field_validator

from app.schemas.password import validate_new_password, validate_password_size


class UserMiniResponse(BaseModel):
    id: int
    name: str
    email: str

    class Config:
        from_attributes = True


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str
    confirm_password: str

    @field_validator("old_password", "confirm_password")
    @classmethod
    def check_password_size(cls, password: str) -> str:
        return validate_password_size(password)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, password: str) -> str:
        return validate_new_password(password)
