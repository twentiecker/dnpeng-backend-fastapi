from passlib.utils import MAX_PASSWORD_SIZE
from pydantic_core import PydanticCustomError


def validate_password_size(password: str) -> str:
    if len(password) > MAX_PASSWORD_SIZE:
        raise PydanticCustomError(
            "password_too_long",
            "Password maksimal {max_length} karakter.",
            {"max_length": MAX_PASSWORD_SIZE},
        )
    return password


def validate_new_password(password: str) -> str:
    validate_password_size(password)
    if not password.strip():
        raise PydanticCustomError(
            "blank_password",
            "Password baru wajib diisi dan tidak boleh hanya berisi whitespace.",
        )
    if len(password) < 5:
        raise PydanticCustomError("short_password", "Password baru minimal 5 karakter.")
    return password
