# Catatan: menambahkan File, Form, dan UploadFile untuk menerima unggahan file Excel via multipart/form-data
from fastapi import (
    APIRouter,
    Depends,
    Query,
    File,
    Form,
    UploadFile,
)
from sqlalchemy.orm import Session
from typing import Optional
from app.api.deps import get_db
# Catatan: mengganti PdbUpsert dengan PdbUpsertSummary sebagai response_model endpoint /upsert
from app.features.pdb.schema import PdbCreate, PdbResponse, PdbUpsertSummary 
from app.features.pdb import service
from app.api.deps import get_db, get_current_user
from app.features.pdb import service
from app.models.user import User

router = APIRouter()


@router.post("/data", response_model=PdbResponse)
def create_pdb(
    data: PdbCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.add_pdb(
        db,
        data.kode_wilayah,
        data.kode,
        data.deskripsi,
        data.satuan,
        data.konversi,
        data.jenis,
        data.periode,
        data.nilai,
    )


@router.get("/data", response_model=list[PdbResponse])
def pdb_data(
    kode_wilayah: str,
    kode: Optional[int] = Query(None),
    jenis: Optional[str] = Query(None),
    periode: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_pdb_data(db, kode_wilayah, kode, jenis, periode)


@router.get("/kode", response_model=list[PdbResponse])
def pdb_kode(
    kode_wilayah: str,
    kode: int,
    jenis: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_pdb_kode(db, kode_wilayah, kode, jenis)


@router.get("/periode", response_model=list[PdbResponse])
def pdb_periode(
    kode_wilayah: str,
    periode: str,
    jenis: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_pdb_periode(db, kode_wilayah, periode, jenis)


@router.get("/timeseries")
def pdb_timeseries(
    kode_wilayah: str,
    kode: int = Query(...),
    jenis: Optional[str] = Query(None),
    start: Optional[str] = None,
    end: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_timeseries(db, kode_wilayah, kode, jenis, start, end)


@router.get("/indikator")
def indikator_list(
    kode_wilayah: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_indikator_list(db, kode_wilayah)


@router.get("/latest", response_model=list[PdbResponse])
def pdb_latest(
    kode_wilayah: str,
    jenis: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_latest(db, kode_wilayah, jenis)


@router.get("/growth")
def pdb_growth(
    kode_wilayah: str,
    kode: int,
    jenis: str,
    type: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_growth_rate(db, kode_wilayah, kode, jenis, type)


@router.get("/annual")
def pdb_annual(
    kode_wilayah: str,
    kode: int,
    jenis: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_annual_data(db, kode_wilayah, kode, jenis)


@router.get("/chart")
def pdb_chart(
    kode_wilayah: str,
    kode: int,
    jenis: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_chart_data(db, kode_wilayah, kode, jenis)


@router.get("/growth/chart")
def pdb_growth_chart(
    kode_wilayah: str,
    kode: int,
    jenis: str,
    type: str = "qtoq",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_growth_chart(db, kode_wilayah, kode, jenis, type)


@router.get("/annual/chart")
def pdb_annual_chart(
    kode_wilayah: str,
    kode: int,
    jenis: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_annual_chart(db, kode_wilayah, kode, jenis)


# Catatan: memperbarui endpoint /upsert eksisting menjadi multipart/form-data (upload file + kode_wilayah) tanpa membuat endpoint duplikat dan tetap dilindungi autentikasi get_current_user
@router.post("/upsert", response_model=PdbUpsertSummary)
async def upsert_pdb(
    file: UploadFile = File(...),
    kode_wilayah: str = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.upsert_pdb_from_file(db, file, kode_wilayah)


@router.delete("/data")
def delete_pdb(
    kode_wilayah: str = Query(...),
    kode: int = Query(...),
    jenis: str = Query(...),
    periode: str = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.delete_pdb(db, kode_wilayah, kode, jenis, periode)
