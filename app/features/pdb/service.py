from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from collections import defaultdict
from app.models.pdb import Pdb
from app.features.pdb import repository as repo
from app.services.timeseries import (
    parse_periode,
    compute_period_growth,
    compute_yony,
    compute_ctoc,
    compute_annual,
)


def add_pdb(
    db: Session,
    kode_wilayah: str,
    kode: str,
    deskripsi: str,
    satuan: str,
    konversi: str,
    jenis: str,
    periode: str,
    nilai: float,
):
    try:
        tahun, freq, period = parse_periode(periode)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    data = Pdb(
        kode_wilayah=kode_wilayah,
        kode=kode,
        deskripsi=deskripsi,
        satuan=satuan,
        konversi=konversi,
        jenis=jenis,
        tahun=tahun,
        freq=freq,
        period=period,
        nilai=nilai,
    )
    try:
        return repo.create_pdb(db, data)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Data dengan kombinasi kode_wilayah, kode, tahun, freq, dan period tersebut sudah ada.",
        )


def upsert_pdb(
    db: Session,
    kode_wilayah: str,
    kode: int,
    deskripsi: str,
    satuan: str,
    konversi: str,
    jenis: str,
    periode: str,
    nilai: float,
):
    try:
        tahun, freq, period = parse_periode(periode)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    data = Pdb(
        kode_wilayah=kode_wilayah,
        kode=kode,
        deskripsi=deskripsi,
        satuan=satuan,
        konversi=konversi,
        jenis=jenis,
        tahun=tahun,
        freq=freq,
        period=period,
        nilai=nilai,
    )
    return repo.upsert_pdb(db, data)


def delete_pdb(
    db: Session,
    kode_wilayah: str,
    kode: int,
    jenis: str,
    periode: str,
):
    try:
        tahun, freq, period = parse_periode(periode)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    existing = repo.get_pdb_unique(db, kode_wilayah, kode, jenis, tahun, freq, period)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data PDB dengan kombinasi kode_wilayah, kode, jenis, dan periode tersebut tidak ditemukan.",
        )

    repo.delete_pdb(db, existing)
    return {
        "message": "Data PDB berhasil dihapus",
        "kode_wilayah": kode_wilayah,
        "kode": kode,
        "jenis": jenis,
        "periode": periode,
    }


def get_pdb_data(
    db: Session,
    kode_wilayah: str,
    kode: int | None,
    jenis: str | None,
    periode: str | None,
):
    tahun = None
    freq = None
    period = None
    if periode:
        tahun, freq, period = parse_periode(periode)
    return repo.filter_pdb(db, kode_wilayah, kode, jenis, tahun, freq, period)


def get_pdb_kode(db: Session, kode_wilayah: str, kode: int, jenis: str | None):
    return repo.get_pdb_by_kode(db, kode_wilayah, kode, jenis)


def get_pdb_periode(db: Session, kode_wilayah: str, periode: str, jenis: str | None):
    return repo.get_pdb_by_periode(db, kode_wilayah, periode, jenis)


def get_timeseries(
    db: Session,
    kode_wilayah: str,
    kode: int,
    jenis: str | None,
    start: int | None,
    end: int | None,
):
    data = repo.query_timeseries(db, kode_wilayah, kode, jenis, start, end)
    return {
        "kode": kode,
        "jenis": jenis,
        "data": [
            {"jenis": d.jenis, "periode": d.periode, "nilai": d.nilai} for d in data
        ],
    }


def get_indikator_list(db: Session, kode_wilayah: str):
    data = repo.get_indikator_list(db, kode_wilayah)
    return [{"kode": d.kode, "deskripsi": d.deskripsi} for d in data]


def get_latest(db: Session, kode_wilayah: str, jenis: str | None):
    return repo.get_latest(db, kode_wilayah, jenis)


def get_growth_rate(db: Session, kode_wilayah: str, kode: int, jenis: str, type: str):
    data = repo.query_timeseries(db, kode_wilayah, kode, jenis)
    if not data:
        return {"kode": kode, "type": type, "data": []}
    if type == "qtoq":
        result = compute_period_growth(data)
    elif type == "yony":
        result = compute_yony(data)
    elif type == "ctoc":
        result = compute_ctoc(data)
    elif type == "annual":
        result = compute_annual(data)
    else:
        result = []
    return {"kode": kode, "jenis": jenis, "type": type, "data": result}


def get_annual_data(db: Session, kode_wilayah: str, kode: int, jenis: str):
    data = repo.query_timeseries(db, kode_wilayah, kode, jenis)
    annual = defaultdict(list)
    for d in data:
        year = d.periode[:4]
        annual[year].append(d.nilai)
    result = []
    for year, values in annual.items():
        result.append({"tahun": year, "nilai": sum(values)})
    return {"kode": kode, "jenis": jenis, "data": result}


def get_chart_data(db: Session, kode_wilayah: str, kode: int, jenis: str):
    data = repo.query_timeseries(db, kode_wilayah, kode, jenis)
    periode = []
    values = []
    for d in data:
        periode.append(d.periode)
        values.append(d.nilai)
    return {
        "kode": kode,
        "jenis": jenis,
        "xAxis": periode,
        "series": [{"name": kode, "data": values}],
    }


def get_growth_chart(db: Session, kode_wilayah: str, kode: int, jenis: str, type: str):
    result = get_growth_rate(db, kode_wilayah, kode, jenis, type)
    periode = []
    nilai = []
    growth = []
    for row in result["data"]:
        periode.append(row["periode"])
        nilai.append(row["nilai"])
        growth.append(row["growth"])
    return {
        "kode": kode,
        "jenis": jenis,
        "type": type,
        "xAxis": periode,
        "series": [
            {
                "name": "nilai",
                "data": nilai,
            },
            {
                "name": f"{type}_growth",
                "data": growth,
            },
        ],
    }


def get_annual_chart(db: Session, kode_wilayah: str, kode: int, jenis: str):
    result = get_annual_data(db, kode_wilayah, kode, jenis)
    tahun = []
    nilai = []
    for row in result["data"]:
        tahun.append(row["tahun"])
        nilai.append(row["nilai"])
    return {
        "kode": kode,
        "jenis": jenis,
        "xAxis": tahun,
        "series": [
            {
                "name": "annual",
                "data": nilai,
            }
        ],
    }
