from enum import Enum

from pydantic import BaseModel, EmailStr, field_validator

from app.schemas.password import validate_new_password


class UserRole(str, Enum):
    pkrt = "pkrt"
    pklnprt = "pklnprt"
    pkp = "pkp"
    pmtb = "pmtb"
    pi = "pi"
    xm = "xm"
    konsolidator = "konsolidator"
    direktur = "direktur"
    dnpeng = "dnpeng"
    dnp = "dnp"
    lapres = "lapres"


class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: UserRole  # 🔥 wajib & tervalidasi otomatis

    @field_validator("password")
    @classmethod
    def check_password(cls, password: str) -> str:
        return validate_new_password(password)


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    role: str

    class Config:
        from_attributes = True
