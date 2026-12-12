from sqlalchemy.orm import Session
from sqlalchemy import (
    func,
    and_,
    or_,
)
from app.models.pkp import Pkp
from app.services.timeseries import parse_periode


def create_pkp(db: Session, data: Pkp):
    db.add(data)
    db.commit()
    db.refresh(data)
    return data


def filter_pkp(
    db: Session,
    kode_wilayah: str,
    kode: str | None = None,
    tahun: int | None = None,
    freq: str | None = None,
    period: int | None = None,
):
    query = db.query(Pkp)
    if kode:
        query = query.filter(Pkp.kode == kode)
    if tahun:
        query = query.filter(Pkp.tahun == tahun)
    if freq:
        query = query.filter(Pkp.freq == freq)
    if period:
        query = query.filter(Pkp.period == period)
    return (
        query.filter(Pkp.kode_wilayah == kode_wilayah)
        .order_by(Pkp.tahun, Pkp.period)
        .all()
    )


def get_pkp_by_kode(db: Session, kode_wilayah: str, kode: str):
    return (
        db.query(Pkp)
        .filter(Pkp.kode_wilayah == kode_wilayah, Pkp.kode == kode)
        .order_by(Pkp.tahun, Pkp.period)
        .all()
    )


def get_pkp_by_periode(db: Session, kode_wilayah: str, periode: str):
    tahun, freq, period = parse_periode(periode)
    return (
        db.query(Pkp)
        .filter(
            Pkp.kode_wilayah == kode_wilayah,
            Pkp.tahun == tahun,
            Pkp.freq == freq,
            Pkp.period == period,
        )
        .all()
    )


def query_timeseries(
    db: Session,
    kode_wilayah: str,
    kode: str,
    start_year: str | None = None,
    end_year: str | None = None,
):
    query = db.query(Pkp).filter(Pkp.kode_wilayah == kode_wilayah, Pkp.kode == kode)
    if start_year:
        tahun, freq, period = parse_periode(start_year)
        query = query.filter(
            or_(
                Pkp.tahun > tahun,
                and_(Pkp.tahun == tahun, Pkp.period >= period),
            )
        )
        query = query.filter(Pkp.freq == freq)
    if end_year:
        tahun, freq, period = parse_periode(end_year)
        query = query.filter(
            or_(
                Pkp.tahun < tahun,
                and_(Pkp.tahun == tahun, Pkp.period <= period),
            )
        )
        query = query.filter(Pkp.freq == freq)
    return query.order_by(Pkp.tahun, Pkp.period).all()


def get_indikator_list(db: Session, kode_wilayah: str):
    return (
        db.query(Pkp.kode, Pkp.deskripsi)
        .filter(Pkp.kode_wilayah == kode_wilayah)
        .distinct()
        .order_by(Pkp.kode)
        .all()
    )


def get_latest(db: Session, kode_wilayah: str):
    sub = (
        db.query(
            Pkp.id,
            func.row_number()
            .over(
                partition_by=(Pkp.kode, Pkp.freq),
                order_by=(Pkp.tahun.desc(), Pkp.period.desc()),
            )
            .label("rn"),
        )
        .filter(Pkp.kode_wilayah == kode_wilayah)
        .subquery()
    )
    data = (
        db.query(Pkp)
        .join(sub, Pkp.id == sub.c.id)
        .filter(sub.c.rn == 1)
        .order_by(Pkp.kode)
        .all()
    )
    return data


def get_pkp_unique(
    db: Session,
    kode_wilayah: str,
    kode: str,
    tahun: int,
    freq: str,
    period: int,
):
    return (
        db.query(Pkp)
        .filter(
            Pkp.kode_wilayah == kode_wilayah,
            Pkp.kode == kode,
            Pkp.tahun == tahun,
            Pkp.freq == freq,
            Pkp.period == period,
        )
        .first()
    )


# Catatan: diperbarui untuk mengecek perubahan nilai (is_changed) sebelum melakukan UPDATE
# dan mengembalikan status aksi ('inserted', 'updated', 'skipped') tanpa db.commit() per baris
# agar seluruh baris dalam 1 file diproses dalam 1 transaksi atomik di layer service
def upsert_pkp(db: Session, data: Pkp):
    existing = get_pkp_unique(
        db,
        data.kode_wilayah,
        data.kode,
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


def delete_pkp(db: Session, obj: Pkp):
    db.delete(obj)
    db.commit()
