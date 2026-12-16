from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.features.monitoring.utils import (
    normalize_internal_external,
    round_monitoring_value,
)

# =====================================
# BASE
# =====================================
class MonitoringBase(BaseModel):
    komponen: str = Field(..., example="PKRT")
    no: int = Field(..., example=1)

    nama_data: str = Field(..., example="Nilai Impor")

    internal_external: Optional[str] = Field(None, example="Eksternal")

    pjk_neraca: Optional[str] = Field(None, example="PJK")

    penanggung_jawab: Optional[str] = Field(
        None, example="Direktorat Statistik Distribusi"
    )

    jumlah_data: int = Field(..., example=13)
    jumlah_datum: int = Field(..., example=23)

    tahun: int = Field(..., example=2026)
    bulan: Optional[int] = Field(None, example=1)

    nilai: Optional[float] = Field(None, example=21)

    freq: str = Field(..., example="MONTHLY")

    keterangan: Optional[str] = Field(None, example="Angka sementara")

    source_file: Optional[str] = None
    uploaded_by: Optional[str] = None


class MonitoringWrite(MonitoringBase):
    internal_external: str = Field(..., example="Eksternal")
    nilai: Optional[Decimal] = Field(None, allow_inf_nan=False, example=21)

    @field_validator("internal_external")
    @classmethod
    def validate_category(cls, value: str) -> str:
        return normalize_internal_external(value)

    @field_validator("nilai")
    @classmethod
    def validate_value(cls, value: Decimal | None) -> Decimal | None:
        return round_monitoring_value(value) if value is not None else None


# =====================================
# CREATE
# =====================================
class MonitoringCreate(MonitoringWrite):
    pass


# =====================================
# UPDATE / UPSERT
# =====================================
class MonitoringUpsert(MonitoringWrite):
    pass


# =====================================
# RESPONSE
# =====================================
class MonitoringResponse(MonitoringBase):
    id: int

    class Config:
        from_attributes = True
