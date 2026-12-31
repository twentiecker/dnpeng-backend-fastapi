from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.features.regional import service

router = APIRouter(dependencies=[Depends(get_current_user)])
Source = Literal["pkrt", "pkp", "pmtb"]


@router.get("/{source}/overview")
def regional_overview(
    source: Source,
    wilayah: list[str] = Query(min_length=1, max_length=38),
    snapshot: bool = False,
    db: Session = Depends(get_db),
):
    return service.overview(db, source, tuple(dict.fromkeys(wilayah)), snapshot)


@router.get("/{source}/series")
def regional_series(
    source: Source,
    wilayah: list[str] = Query(min_length=1, max_length=38),
    kode: list[str] = Query(min_length=1, max_length=5),
    db: Session = Depends(get_db),
):
    return service.series(db, source, tuple(dict.fromkeys(wilayah)), tuple(sorted(set(kode))))


@router.get("/{source}/pdb")
def regional_pdb(
    source: Source,
    wilayah: list[str] = Query(min_length=1, max_length=38),
    kode: int = Query(ge=10000, lt=50000),
    measure: Literal["nilai", "pertumbuhan"] = "nilai",
    aggregation: Literal["quarterly", "yearly"] = "quarterly",
    method: Literal["qtoq", "yony", "ctoc", "annual"] = "qtoq",
    snapshot: bool = False,
    db: Session = Depends(get_db),
):
    if kode // 10000 != {"pkrt": 1, "pkp": 3, "pmtb": 4}[source]:
        raise HTTPException(422, "Kode PDB tidak cocok dengan sumber Regional")
    return service.pdb_series(db, tuple(sorted(set(wilayah))), kode, measure, aggregation, method, snapshot)
