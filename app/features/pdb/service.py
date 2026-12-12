# Catatan: import tambahan untuk membaca file Excel di memori (BytesIO), menerima UploadFile, memvalidasi setiap baris menggunakan PdbCreate, serta memvalidasi kode_wilayah ke MasterWilayah
from io import BytesIO
import pandas as pd
from fastapi import UploadFile
from pydantic import ValidationError
from app.features.pdb.schema import PdbCreate
from app.models.master_wilayah import MasterWilayah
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


# Catatan: daftar kolom wajib dan nama sheet sesuai struktur file Excel modul PDB ('ADHB' & 'ADHK') berbeda dari modul lain karena PDB memiliki kolom 'Jenis' (ADHB/ADHK) dan tidak memiliki kolom 'Konversi' di Excel
REQUIRED_COLUMNS = {"Kode", "Deskripsi", "Satuan", "Jenis"}
TARGET_SHEETS = ["ADHB", "ADHK"]


# Catatan: menggantikan fungsi upsert single-object menjadi pemrosesan batch file Excel dengan mempertahankan validasi schema (PdbCreate) dan transaksi atomik (commit/rollback)
async def upsert_pdb_from_file(
    db: Session,
    file: UploadFile,
    kode_wilayah: str = "00",
):
    # Catatan: validasi format ekstensi file sebelum dibaca ke memori
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Format file harus berupa Excel (.xlsx atau .xls)",
        )

    # Catatan: validasi kode_wilayah ke master_wilayah agar kode yang tidak terdaftar mengembalikan 400 Bad Request yang jelas, bukan 500 ForeignKeyViolation dari database
    wilayah = (
        db.query(MasterWilayah)
        .filter(MasterWilayah.kode_wilayah == kode_wilayah)
        .first()
    )
    if not wilayah:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"kode_wilayah '{kode_wilayah}' tidak ditemukan di master_wilayah",
        )

    content = await file.read()
    try:
        excel_file = pd.ExcelFile(BytesIO(content))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File Excel tidak dapat dibaca: {str(e)}",
        )

    sheets_to_read = [s for s in TARGET_SHEETS if s in excel_file.sheet_names]
    if not sheets_to_read:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Sheet tidak ditemukan. Sheet yang diharapkan: {TARGET_SHEETS}",
        )

    inserted = 0
    updated = 0
    skipped = 0

    try:
        for sheet in sheets_to_read:
            df = pd.read_excel(excel_file, sheet_name=sheet)
            missing_cols = REQUIRED_COLUMNS - set(df.columns)
            if missing_cols:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Kolom wajib tidak ditemukan pada sheet '{sheet}': {sorted(missing_cols)}",
                )

            # Catatan: transformasi tabel dari format wide (kolom periode melebar) menjadi format long per periode
            df_long = df.melt(
                id_vars=["Kode", "Deskripsi", "Satuan", "Jenis"],
                var_name="periode",
                value_name="nilai",
            )

            for idx, row in df_long.iterrows():
                # Catatan: konversi nilai Kode dari Excel ke integer sesuai tipe kolom kode pada model Pdb
                try:
                    kode_val = int(float(row["Kode"]))
                except (ValueError, TypeError):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Kode tidak valid pada sheet '{sheet}' baris {idx + 2}: {row['Kode']}",
                    )

                raw_nilai = row["nilai"]
                if pd.isna(raw_nilai) or str(raw_nilai).strip() == "":
                    nilai_val = 0.0
                else:
                    cleaned = str(raw_nilai).replace(",", "").strip()
                    try:
                        nilai_val = float(cleaned)
                    except ValueError:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Nilai tidak valid pada sheet '{sheet}' baris {idx + 2}: {raw_nilai}",
                        )

                # Catatan: konversi diisi None (null) karena Excel PDB tidak memiliki kolom Konversi; jika ada kolom Konversi opsional di masa depan tetap dibaca aman
                raw_konversi = row["Konversi"] if "Konversi" in df_long.columns else None
                konversi_val = (
                    None
                    if raw_konversi is None
                    or pd.isna(raw_konversi)
                    or not str(raw_konversi).strip()
                    else str(raw_konversi).strip()
                )

                # Catatan: jenis diambil dari kolom 'Jenis' pada Excel (atau fallback ke nama sheet ADHB/ADHK)
                raw_jenis = row["Jenis"]
                jenis_val = (
                    sheet
                    if pd.isna(raw_jenis) or not str(raw_jenis).strip()
                    else str(raw_jenis).strip().upper()
                )

                # Catatan: mendaur ulang validator PdbCreate agar aturan validasi tiap field tetap konsisten
                try:
                    validated = PdbCreate(
                        kode_wilayah=kode_wilayah,
                        kode=kode_val,
                        deskripsi=str(row["Deskripsi"]).strip(),
                        satuan=str(row["Satuan"]).strip(),
                        konversi=konversi_val,
                        jenis=jenis_val,
                        periode=str(row["periode"]).strip(),
                        nilai=nilai_val,
                    )
                except ValidationError as ve:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Validasi gagal pada sheet '{sheet}' (kode={kode_val}, jenis={jenis_val}, periode={row['periode']}): {ve.errors()}",
                    )

                tahun, freq, period = parse_periode(validated.periode)
                record = Pdb(
                    kode_wilayah=validated.kode_wilayah,
                    kode=validated.kode,
                    deskripsi=validated.deskripsi,
                    satuan=validated.satuan,
                    konversi=validated.konversi,
                    jenis=validated.jenis,
                    tahun=tahun,
                    freq=freq,
                    period=period,
                    nilai=validated.nilai,
                )

                action = repo.upsert_pdb(db, record)
                if action == "inserted":
                    inserted += 1
                elif action == "updated":
                    updated += 1
                else:
                    skipped += 1

        # Catatan: satu kali commit di akhir agar seluruh pemrosesan file bersifat atomik
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Gagal memproses upsert file PDB: {str(e)}",
        )

    return {
        "message": "Proses upsert file PDB selesai",
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "total_processed": inserted + updated + skipped,
    }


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
