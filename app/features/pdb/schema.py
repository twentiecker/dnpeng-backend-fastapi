from app.features.master_wilayah.schema import MiniWilayahResponse
from typing import Optional # Catatan: import Optional ditambahkan untuk mendukung nilai null (None) sementara pada field konversi
from pydantic import BaseModel, field_validator
import re


class PdbCreate(BaseModel):
    kode_wilayah: str
    kode: int
    deskripsi: str
    satuan: str
    konversi: Optional[str] = None # Catatan: konversi dibuat Optional (boleh null) sementara sesuai arahan evaluasi, karena file Excel PDB tidak memiliki kolom Konversi
    jenis: str
    periode: str
    nilai: float

    @field_validator("kode")
    def validate_kode(cls, v):
        if v is None:
            raise ValueError("kode tidak boleh kosong")
        if v <= 0:
            raise ValueError("kode harus lebih dari 0")
        return v

    @field_validator("deskripsi")
    def validate_deskripsi(cls, v):
        if not v.strip():
            raise ValueError("deskripsi tidak boleh kosong")
        return v

    @field_validator("jenis")
    def validate_jenis(cls, v):
        if not v.strip():
            raise ValueError("jenis tidak boleh kosong")
        if v not in {"ADHB", "ADHK"}:
            raise ValueError("jenis data hanya boleh ADHB atau ADHK")
        return v

    @field_validator("periode")
    def validate_periode(cls, v):
        if not re.match(r"^\d{4}Q[1-4]$", v):
            raise ValueError("periode harus format YYYYQ1-4 (contoh: 2020Q1)")
        return v

    @field_validator("nilai")
    def validate_nilai(cls, v):
        if v is None:
            raise ValueError("nilai tidak boleh kosong")
        if not isinstance(v, (int, float)):
            raise ValueError("nilai harus berupa angka")
        return v


class PdbResponse(BaseModel):
    kode: int
    deskripsi: str
    satuan: str
    konversi: Optional[str] = None  # Catatan: diubah menjadi Optional[str] agar endpoint GET tidak error saat membaca baris dengan konversi NULL
    jenis: str
    periode: str
    nilai: float
    # wilayah: MiniWilayahResponse


class Config:
    from_attributes = True


class PdbUpsert(PdbCreate):
    pass

class PdbUpsertSummary(BaseModel):
    message: str
    inserted: int
    updated: int
    skipped: int
    total_processed: int