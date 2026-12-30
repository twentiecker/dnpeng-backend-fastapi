from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.features.nasional import service

router = APIRouter(dependencies=[Depends(get_current_user)])

Source = Literal["pkrt", "pkp", "pmtb", "eksim", "pdb"]
Range = Literal["1Y", "5Y", "8Y"]


@router.get("/dashboard")
def dashboard(
    wilayah: str = Query(min_length=1, max_length=20),
    komponen: int | None = None,
    range: Range = "8Y",
    db: Session = Depends(get_db),
):
    return service.dashboard(db, wilayah, komponen, int(range[:-1]))


@router.get("/series")
def series(
    wilayah: str = Query(min_length=1, max_length=20),
    source: Source = "pdb",
    kode: list[str] = Query(min_length=1, max_length=5),
    range: Range = "8Y",
    measure: Literal["nilai", "pertumbuhan"] = "nilai",
    db: Session = Depends(get_db),
):
    return service.series(db, wilayah, source, tuple(sorted(set(kode))), int(range[:-1]), measure)
