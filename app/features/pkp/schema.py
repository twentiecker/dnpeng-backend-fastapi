from app.features.master_wilayah.schema import MiniWilayahResponse
from typing import Annotated, Any # Catatan : Menambahkan tipe Annotated untuk membuat tipe kustom & Any untuk parameter input mentah (mode="before")
from pydantic import BaseModel, field_validator, BeforeValidator # Catatan : Menambahkan BeforeValidator untuk menjalankan normalisasi sebelum pengecekan enum
from enum import Enum
import re


class KonversiEnum(str, Enum):
    AVG = "AVG"
    SUM = "SUM"
    LAST = "LAST"
    NONE = "NONE"

# Catatan : menambahkan helper normalisasi agar input kosong (None/"") maupun nilai di luar enum utama otomatis menjadi KonversiEnum.NONE
def _normalize_konversi_value(v: Any) -> KonversiEnum:
    if v is None:
        return KonversiEnum.NONE
    val = str(v).strip().upper()
    if val in {"AVG", "SUM", "LAST"}:
        return KonversiEnum(val)
    return KonversiEnum.NONE

# Catatan : menambahkan tipe kustom dengan BeforeValidator agar normalisasi konversi otomatis berjalan di semua schema yang memakainya
NormalizedKonversi = Annotated[KonversiEnum, BeforeValidator(_normalize_konversi_value)]


class PkpCreate(BaseModel):
    kode_wilayah: str
    kode: str
    deskripsi: str
    satuan: str
    konversi: NormalizedKonversi = KonversiEnum.NONE # Catatan : wajib terisi sesuai DB NOT NULL dengan default KonversiEnum.NONE
    periode: str
    nilai: float

    @field_validator("kode")
    def validate_kode(cls, v):
        if not re.match(r"^[A-Za-z0-9]+$", v):
            raise ValueError("kode hanya boleh huruf dan angka")
        if len(v) > 10:
            raise ValueError("kode maksimal 10 karakter")
        return v

    @field_validator("deskripsi")
    def validate_deskripsi(cls, v):
        if not v.strip():
            raise ValueError("deskripsi tidak boleh kosong")
        return v

    @field_validator("satuan")
    def validate_satuan(cls, v):
        if not v.strip():
            raise ValueError("satuan tidak boleh kosong")
        if not re.match(r"^[A-Za-z0-9/%\s]+$", v):
            raise ValueError("satuan hanya boleh huruf, angka, spasi, /, %")
        return v

    # Dinonaktifkan: validator lama digantikan oleh tipe NormalizedKonversi
    # @field_validator("konversi", mode="before")
    # def normalize_konversi(cls, v):
    #     # Catatan: menangani nilai None atau string kosong dari Excel agar tetap menjadi None
    #     if v is None or (isinstance(v, str) and not v.strip()):
    #         return None
    #     if isinstance(v, str):
    #         return v.upper()
    #     return v

    @field_validator("periode")
    def validate_periode(cls, v):
        if not re.match(r"^\d{4}(Q[1-4]|M([1-9]|1[0-2]))$", v):
            raise ValueError(
                "periode harus format YYYYQ1-4 atau YYYYM1-12 (contoh: 2019Q1 atau 2019M12)"
            )
        return v

    @field_validator("nilai")
    def validate_nilai(cls, v):
        if v is None:
            return v  # ⬅️ boleh kosong
        if not isinstance(v, (int, float)):
            raise ValueError("nilai harus berupa angka")
        return v


class PkpResponse(BaseModel):
    kode: str
    deskripsi: str
    satuan: str
    konversi: NormalizedKonversi = KonversiEnum.NONE
    periode: str
    nilai: float

    class Config:
        from_attributes = True


class PkpUpsert(PkpCreate):
    pass


# ======================================================
# Schema Agregator
# ======================================================
class AggregatorSeries(BaseModel):
    periods: list[str]
    data: list[float | None]


class AggregatorIndicator(BaseModel):
    kode: str
    deskripsi: str
    satuan: str
    freq: str
    konversi: NormalizedKonversi = KonversiEnum.NONE


class AggregatorSeriesGroup(BaseModel):
    monthly: AggregatorSeries
    quarterly: AggregatorSeries
    yearly: AggregatorSeries


class AggregatorGrowthGroup(BaseModel):
    mtom: AggregatorSeries
    yony_m: AggregatorSeries
    ytod: AggregatorSeries
    qtoq: AggregatorSeries
    yony: AggregatorSeries
    ctoc: AggregatorSeries
    annual: AggregatorSeries


class AggregatorItem(BaseModel):
    indikator: AggregatorIndicator
    series: AggregatorSeriesGroup
    growth: AggregatorGrowthGroup


class PkpAggregatorResponse(BaseModel):
    data: dict[str, AggregatorItem]

class PkpUpsertSummary(BaseModel):
    message: str
    inserted: int
    updated: int
    skipped: int
    total_processed: int