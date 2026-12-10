from sqlalchemy.orm import Session
from sqlalchemy import (
    func,
    and_,
    or_,
)
from app.models.pmtb import Pmtb
from app.services.timeseries import parse_periode


def create_pmtb(db: Session, data: Pmtb):
    db.add(data)
    db.commit()
    db.refresh(data)
    return data


def filter_pmtb(
    db: Session,
    kode_wilayah: str,
    kode: str | None = None,
    tahun: int | None = None,
    freq: str | None = None,
    period: int | None = None,
):
    query = db.query(Pmtb)
    if kode:
        query = query.filter(Pmtb.kode == kode)
    if tahun:
        query = query.filter(Pmtb.tahun == tahun)
    if freq:
        query = query.filter(Pmtb.freq == freq)
    if period:
        query = query.filter(Pmtb.period == period)
    return (
        query.filter(Pmtb.kode_wilayah == kode_wilayah)
        .order_by(Pmtb.tahun, Pmtb.period)
        .all()
    )


def get_pmtb_by_kode(db: Session, kode_wilayah: str, kode: str):
    return (
        db.query(Pmtb)
        .filter(Pmtb.kode_wilayah == kode_wilayah, Pmtb.kode == kode)
        .order_by(Pmtb.tahun, Pmtb.period)
        .all()
    )


def get_pmtb_by_periode(db: Session, kode_wilayah: str, periode: str):
    tahun, freq, period = parse_periode(periode)
    return (
        db.query(Pmtb)
        .filter(
            Pmtb.kode_wilayah == kode_wilayah,
            Pmtb.tahun == tahun,
            Pmtb.freq == freq,
            Pmtb.period == period,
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
    query = db.query(Pmtb).filter(Pmtb.kode_wilayah == kode_wilayah, Pmtb.kode == kode)
    if start_year:
        tahun, freq, period = parse_periode(start_year)
        query = query.filter(
            or_(
                Pmtb.tahun > tahun,
                and_(Pmtb.tahun == tahun, Pmtb.period >= period),
            )
        )
        query = query.filter(Pmtb.freq == freq)
    if end_year:
        tahun, freq, period = parse_periode(end_year)
        query = query.filter(
            or_(
                Pmtb.tahun < tahun,
                and_(Pmtb.tahun == tahun, Pmtb.period <= period),
            )
        )
        query = query.filter(Pmtb.freq == freq)
    return query.order_by(Pmtb.tahun, Pmtb.period).all()


def get_indikator_list(db: Session, kode_wilayah: str):
    return (
        db.query(Pmtb.kode, Pmtb.deskripsi)
        .filter(Pmtb.kode_wilayah == kode_wilayah)
        .distinct()
        .order_by(Pmtb.kode)
        .all()
    )


def get_latest(db: Session, kode_wilayah: str):
    sub = (
        db.query(
            Pmtb.id,
            func.row_number()
            .over(
                partition_by=(Pmtb.kode, Pmtb.freq),
                order_by=(Pmtb.tahun.desc(), Pmtb.period.desc()),
            )
            .label("rn"),
        )
        .filter(Pmtb.kode_wilayah == kode_wilayah)
        .subquery()
    )
    data = db.query(Pmtb).join(sub, Pmtb.id == sub.c.id).filter(sub.c.rn == 1).all()
    return data


def get_pmtb_unique(
    db: Session,
    kode_wilayah: str,
    kode: str,
    tahun: int,
    freq: str,
    period: int,
):
    return (
        db.query(Pmtb)
        .filter(
            Pmtb.kode_wilayah == kode_wilayah,
            Pmtb.kode == kode,
            Pmtb.tahun == tahun,
            Pmtb.freq == freq,
            Pmtb.period == period,
        )
        .first()
    )


# Catatan: diperbarui untuk mengecek perubahan nilai (is_changed) sebelum melakukan UPDATE
# dan mengembalikan status aksi ('inserted', 'updated', 'skipped') tanpa db.commit() per baris
# agar seluruh baris dalam 1 file diproses dalam 1 transaksi atomik di layer service
def upsert_pmtb(db: Session, data: Pmtb):
    existing = get_pmtb_unique(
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


def delete_pmtb(db: Session, obj: Pmtb):
    db.delete(obj)
    db.commit()
