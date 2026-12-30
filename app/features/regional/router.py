from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.features.regional import service

router = APIRouter(dependencies=[Depends(get_current_user)])


@router.get("/pkrt/overview")
def pkrt_overview(
    wilayah: list[str] = Query(min_length=1, max_length=38),
    db: Session = Depends(get_db),
):
    return service.pkrt_overview(db, tuple(dict.fromkeys(wilayah)))


@router.get("/pkrt/series")
def pkrt_series(
    wilayah: list[str] = Query(min_length=1, max_length=38),
    kode: list[str] = Query(min_length=1, max_length=5),
    db: Session = Depends(get_db),
):
    return service.pkrt_series(db, tuple(dict.fromkeys(wilayah)), tuple(sorted(set(kode))))


@router.get("/pkrt/pdb")
def pkrt_pdb(
    wilayah: list[str] = Query(min_length=1, max_length=38),
    kode: int = Query(ge=10000, lt=20000),
    measure: Literal["nilai", "pertumbuhan"] = "nilai",
    aggregation: Literal["quarterly", "yearly"] = "quarterly",
    method: Literal["qtoq", "yony", "ctoc", "annual"] = "qtoq",
    db: Session = Depends(get_db),
):
    return service.pkrt_pdb(db, tuple(sorted(set(wilayah))), kode, measure, aggregation, method)
