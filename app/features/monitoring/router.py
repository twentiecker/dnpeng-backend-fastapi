from fastapi import (
    APIRouter,
    Depends,
    Query,
    UploadFile,
    File,
    HTTPException,
)
from sqlalchemy.orm import Session
from typing import Optional, List

from app.api.deps import get_current_user, get_db, require_role

from app.features.monitoring.schema import (
    MonitoringCreate,
    MonitoringUpsert,
    MonitoringResponse,
)

from app.features.monitoring import service
from app.features.monitoring.utils import MonitoringExcelError
from app.models.user import User


router = APIRouter(dependencies=[Depends(get_current_user)])
require_monitoring_admin = require_role("admin")
PROGRESS_GROUP_COLUMNS = {
    "komponen",
    "no",
    "nama_data",
    "internal_external",
    "pjk_neraca",
    "penanggung_jawab",
    "tahun",
    "bulan",
    "freq",
}


def progress_group_columns(group_by: str = Query(...)) -> list[str]:
    columns = [column.strip() for column in group_by.split(",")]
    if any(column not in PROGRESS_GROUP_COLUMNS for column in columns) or len(
        set(columns)
    ) != len(columns):
        raise HTTPException(
            status_code=422, detail="Kolom group_by tidak valid atau berulang"
        )
    return columns


# =====================================
# UPLOAD EXCEL
# =====================================
@router.post("/upload")
def upload_excel(
    file: UploadFile = File(...),
    current_admin: User = Depends(require_monitoring_admin),
    db: Session = Depends(get_db),
):
    try:
        return service.upload_monitoring_excel(
            db=db, file=file, uploaded_by=current_admin.email
        )
    except MonitoringExcelError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"message": str(exc), "errors": exc.errors},
        ) from exc


# =====================================
# GET ALL
# =====================================
@router.get("/", response_model=List[MonitoringResponse])
def get_all(db: Session = Depends(get_db)):
    return service.get_all_monitoring(db)


# =====================================
# FILTER
# =====================================
@router.get("/filter", response_model=List[MonitoringResponse])
def get_filter(
    tahun: Optional[int] = Query(None),
    bulan: Optional[int] = Query(None),
    freq: Optional[str] = Query(None),
    komponen: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    return service.get_monitoring_by_filter(
        db=db, tahun=tahun, bulan=bulan, freq=freq, komponen=komponen
    )


# =====================================
# CREATE
# =====================================
@router.post(
    "/", response_model=MonitoringResponse, dependencies=[Depends(require_monitoring_admin)]
)
def create(payload: MonitoringCreate, db: Session = Depends(get_db)):
    return service.create_monitoring(db=db, payload=payload)


# =====================================
# UPSERT SINGLE
# =====================================
@router.post("/upsert", dependencies=[Depends(require_monitoring_admin)])
def upsert(payload: MonitoringUpsert, db: Session = Depends(get_db)):
    return service.upsert_monitoring(db=db, payload=payload)


# =====================================
# DELETE BY YEAR
# =====================================
@router.delete("/year/{tahun}", dependencies=[Depends(require_monitoring_admin)])
def delete_by_year(tahun: int, db: Session = Depends(get_db)):
    return service.delete_monitoring_by_year(db=db, tahun=tahun)


# =====================================
# PROGRESS
# =====================================
@router.get("/progress")
def progress(
    group_by: list[str] = Depends(progress_group_columns),
    triwulan: Optional[int] = Query(None, ge=1, le=4),
    tahun: Optional[int] = Query(None, ge=1, le=9999),
    db: Session = Depends(get_db),
):
    return service.get_progress_service(db, group_by, triwulan, tahun)


# =====================================
# CHART PROGRESS
# =====================================
@router.get("/chart")
def chart(
    group_by: list[str] = Depends(progress_group_columns),
    triwulan: Optional[int] = Query(None, ge=1, le=4),
    tahun: Optional[int] = Query(None, ge=1, le=9999),
    db: Session = Depends(get_db),
):
    return service.get_chart_service(db, group_by, triwulan, tahun)


@router.get("/years", response_model=list[int])
def years(db: Session = Depends(get_db)):
    return service.get_monitoring_years(db)


# =====================================
# SUMMARY
# =====================================
@router.get("/summary/{tahun}")
def summary(tahun: int, db: Session = Depends(get_db)):
    return service.get_summary_monthly(db=db, tahun=tahun)
