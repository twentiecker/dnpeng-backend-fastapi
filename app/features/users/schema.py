from passlib.utils import MAX_PASSWORD_SIZE
from pydantic import BaseModel, field_validator
from pydantic_core import PydanticCustomError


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

    @field_validator("old_password", "new_password", "confirm_password")
    @classmethod
    def validate_password_size(cls, password: str) -> str:
        if len(password) > MAX_PASSWORD_SIZE:
            raise PydanticCustomError(
                "password_too_long",
                "Password maksimal {max_length} karakter.",
                {"max_length": MAX_PASSWORD_SIZE},
            )
        return password

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, password: str) -> str:
        if not password.strip():
            raise PydanticCustomError(
                "blank_password", "Password baru wajib diisi dan tidak boleh hanya berisi whitespace."
            )
        if len(password) < 5:
            raise PydanticCustomError("short_password", "Password baru minimal 5 karakter.")
        return password
