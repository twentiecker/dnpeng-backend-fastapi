# Catatan: menambahkan File, Form, dan UploadFile untuk menerima unggahan file Excel via multipart/form-data
from fastapi import (
    APIRouter,
    Depends,
    Query,
    Form,
    UploadFile,
    File,
)
from sqlalchemy.orm import Session
from typing import Optional
from app.api.deps import get_db
from app.features.pkrt.schema import (
    PkrtCreate,
    PkrtUpsertSummary,
    PkrtResponse,
    PkrtAggregatorResponse,
)
from app.api.deps import get_db, get_current_user
from app.models.user import User
from app.features.pkrt import service

router = APIRouter()


@router.post("/data", response_model=PkrtResponse)
def create_pkrt(
    data: PkrtCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    return service.add_pkrt(
        db,
        data.kode_wilayah,
        data.kode,
        data.deskripsi,
        data.satuan,
        data.konversi,
        data.periode,
        data.nilai,
    )


@router.get("/data", response_model=list[PkrtResponse])
def pkrt_data(
    kode_wilayah: Optional[str] = Query(None),
    kode: Optional[str] = Query(None),
    periode: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_pkrt_data(db, kode_wilayah, kode, periode)


@router.get("/kode", response_model=list[PkrtResponse])
def pkrt_kode(
    kode_wilayah: str,
    kode: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_pkrt_kode(db, kode_wilayah, kode)


@router.get("/periode", response_model=list[PkrtResponse])
def pkrt_periode(
    kode_wilayah: str,
    periode: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_pkrt_periode(db, kode_wilayah, periode)


@router.get("/timeseries")
def pkrt_timeseries(
    kode_wilayah: str,
    kode: str = Query(...),
    start: Optional[str] = None,
    end: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_timeseries(db, kode_wilayah, kode, start, end)


@router.get("/indikator")
def indikator_list(
    kode_wilayah: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_indikator_list(db, kode_wilayah)


@router.get("/latest", response_model=list[PkrtResponse])
def pkrt_latest(
    kode_wilayah: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_latest(db, kode_wilayah)


@router.get("/growth")
def pkrt_growth(
    kode_wilayah: str,
    kode: str,
    type: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_growth_rate(db, kode_wilayah, kode, type)


@router.get("/quarter")
def pkrt_quarter(
    kode_wilayah: str,
    kode: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_quarter_data(db, kode_wilayah, kode)


@router.get("/annual")
def pkrt_annual(
    kode_wilayah: str,
    kode: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_annual_data(db, kode_wilayah, kode)


@router.get("/chart")
def pkrt_chart(
    kode_wilayah: str,
    kode: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_chart_data(db, kode_wilayah, kode)


@router.get("/growth/chart")
def pkrt_growth_chart(
    kode_wilayah: str,
    kode: str,
    type: str = "qtoq",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_growth_chart(db, kode_wilayah, kode, type)


@router.get("/quarter/chart")
def pkrt_quarter_chart(
    kode_wilayah: str,
    kode: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_quarter_chart(db, kode_wilayah, kode)


@router.get("/annual/chart")
def pkrt_annual_chart(
    kode_wilayah: str,
    kode: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_annual_chart(db, kode_wilayah, kode)


# =====================================
# Aggregator Router
# =====================================
@router.get(
    "/aggregated",
    response_model=PkrtAggregatorResponse,
)
def get_aggregated_data(
    kode_wilayah: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.get_aggregated_data(
        db,
        kode_wilayah,
    )


# =====================================
# Upsert Data
# =====================================
@router.post("/upsert", response_model=PkrtUpsertSummary)
async def upsert_pkrt(
    file: UploadFile = File(...),
    kode_wilayah: str = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await service.upsert_pkrt_from_file(db, file, kode_wilayah)

# =====================================
# Delete Data
# =====================================
@router.delete("/data")
def delete_pkrt(
    kode_wilayah: str = Query(...),
    kode: str = Query(...),
    periode: str = Query(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return service.delete_pkrt(db, kode_wilayah, kode, periode)
