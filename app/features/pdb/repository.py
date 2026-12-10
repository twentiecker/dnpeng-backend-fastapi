from sqlalchemy.orm import Session
from sqlalchemy import (
    func,
    and_,
    or_,
)
from app.models.pdb import Pdb
from app.services.timeseries import parse_periode


def create_pdb(db: Session, data: Pdb):
    db.add(data)
    db.commit()
    db.refresh(data)
    return data


def filter_pdb(
    db: Session,
    kode_wilayah: str,
    kode: str | None = None,
    jenis: str | None = None,
    tahun: int | None = None,
    freq: str | None = None,
    period: int | None = None,
):
    query = db.query(Pdb)
    if kode:
        query = query.filter(Pdb.kode == kode)
    if jenis:
        query = query.filter(Pdb.jenis == jenis)
    if tahun:
        query = query.filter(Pdb.tahun == tahun)
    if freq:
        query = query.filter(Pdb.freq == freq)
    if period:
        query = query.filter(Pdb.period == period)
    return (
        query.filter(Pdb.kode_wilayah == kode_wilayah)
        .order_by(Pdb.kode, Pdb.tahun, Pdb.period)
        .all()
    )


def get_pdb_by_kode(
    db: Session,
    kode_wilayah: str,
    kode: int,
    jenis: str | None = None,
):
    query = db.query(Pdb)
    if jenis:
        query = query.filter(Pdb.jenis == jenis)
    return (
        query.filter(Pdb.kode_wilayah == kode_wilayah, Pdb.kode == kode)
        .order_by(Pdb.kode, Pdb.tahun, Pdb.period)
        .all()
    )


def get_pdb_by_periode(
    db: Session,
    kode_wilayah: str,
    periode: str,
    jenis: str | None = None,
):
    tahun, freq, period = parse_periode(periode)

    query = db.query(Pdb)
    if jenis:
        query = query.filter(Pdb.jenis == jenis)

    return (
        query.filter(
            Pdb.kode_wilayah == kode_wilayah,
            Pdb.tahun == tahun,
            Pdb.freq == freq,
            Pdb.period == period,
        )
        .order_by(Pdb.kode)
        .all()
    )


def query_timeseries(
    db: Session,
    kode_wilayah: str,
    kode: str,
    jenis: str | None = None,
    start_year: str | None = None,
    end_year: str | None = None,
):
    query = db.query(Pdb).filter(Pdb.kode_wilayah == kode_wilayah, Pdb.kode == kode)
    if jenis:
        query = query.filter(Pdb.jenis == jenis)
    if start_year:
        tahun, freq, period = parse_periode(start_year)
        query = query.filter(
            or_(
                Pdb.tahun > tahun,
                and_(Pdb.tahun == tahun, Pdb.period >= period),
            )
        )
        query = query.filter(Pdb.freq == freq)
    if end_year:
        tahun, freq, period = parse_periode(end_year)
        query = query.filter(
            or_(
                Pdb.tahun < tahun,
                and_(Pdb.tahun == tahun, Pdb.period <= period),
            )
        )
        query = query.filter(Pdb.freq == freq)
    return query.order_by(Pdb.tahun, Pdb.period).all()


def get_indikator_list(db: Session, kode_wilayah: str):
    return (
        db.query(Pdb.kode, Pdb.deskripsi)
        .filter(Pdb.kode_wilayah == kode_wilayah)
        .distinct()
        .order_by(Pdb.kode)
        .all()
    )


def get_latest(db: Session, kode_wilayah: str, jenis: str | None = None):
    sub = (
        db.query(
            Pdb.id,
            func.row_number()
            .over(
                partition_by=(Pdb.kode, Pdb.jenis, Pdb.freq),
                order_by=(Pdb.tahun.desc(), Pdb.period.desc()),
            )
            .label("rn"),
        )
        .filter(Pdb.kode_wilayah == kode_wilayah)
        .subquery()
    )
    query = db.query(Pdb)
    if jenis:
        query = query.filter(Pdb.jenis == jenis)
    data = (
        query.join(sub, Pdb.id == sub.c.id)
        .filter(sub.c.rn == 1)
        .order_by(Pdb.kode)
        .all()
    )
    return data


def get_pdb_unique(
    db: Session,
    kode_wilayah: str,
    kode: int,
    jenis: str,
    tahun: int,
    freq: str,
    period: int,
):
    return (
        db.query(Pdb)
        .filter(
            Pdb.kode_wilayah == kode_wilayah,
            Pdb.kode == kode,
            Pdb.jenis == jenis,
            Pdb.tahun == tahun,
            Pdb.freq == freq,
            Pdb.period == period,
        )
        .first()
    )


# Catatan: diperbarui untuk mengecek perubahan nilai (is_changed) sebelum melakukan UPDATE dan mengembalikan status aksi ('inserted', 'updated', 'skipped') tanpa db.commit() per baris agar seluruh baris dalam 1 file diproses dalam 1 transaksi atomik di layer service
def upsert_pdb(db: Session, data: Pdb) -> str:
    existing = get_pdb_unique(
        db,
        data.kode_wilayah,
        data.kode,
        data.jenis,
        data.tahun,
        data.freq,
        data.period,
    )
    if existing:
        is_changed = (
            existing.deskripsi != data.deskripsi
            or existing.satuan != data.satuan
            or existing.konversi != data.konversi
            or existing.nilai != data.nilai
        )
        if not is_changed:
            return "skipped"

        existing.deskripsi = data.deskripsi
        existing.satuan = data.satuan
        existing.konversi = data.konversi
        existing.nilai = data.nilai
        return "updated"

    db.add(data)
    return "inserted"


def delete_pdb(db: Session, obj: Pdb):
    db.delete(obj)
    db.commit()
