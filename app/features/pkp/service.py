# Catatan: import tambahan untuk membaca file Excel di memori (BytesIO), menerima UploadFile,
# memvalidasi setiap baris menggunakan PkpCreate, serta memvalidasi kode_wilayah ke MasterWilayah
from io import BytesIO
import pandas as pd
from fastapi import UploadFile
from pydantic import ValidationError
from app.features.pkp.schema import PkpCreate
from app.models.master_wilayah import MasterWilayah
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from collections import defaultdict
from app.models.pkp import Pkp
from app.features.pkp import repository as repo
from app.services.timeseries import (
    parse_periode,
    monthly_to_quarterly,
    compute_period_growth,
    compute_yony,
    compute_ctoc,
    compute_annual,
)


def add_pkp(
    db: Session,
    kode_wilayah: str,
    kode: str,
    deskripsi: str,
    satuan: str,
    konversi: str,
    periode: str,
    nilai: float,
):
    try:
        tahun, freq, period = parse_periode(periode)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    data = Pkp(
        kode_wilayah=kode_wilayah,
        kode=kode,
        deskripsi=deskripsi,
        satuan=satuan,
        konversi=konversi,
        tahun=tahun,
        freq=freq,
        period=period,
        nilai=nilai,
    )
    try:
        return repo.create_pkp(db, data)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Data dengan kombinasi kode_wilayah, kode, tahun, freq, dan period tersebut sudah ada.",
        )


def get_pkp_data(
    db: Session, kode_wilayah: str | None, kode: str | None, periode: str | None
):
    tahun = None
    freq = None
    period = None
    if periode:
        tahun, freq, period = parse_periode(periode)
    return repo.filter_pkp(db, kode_wilayah, kode, tahun, freq, period)


def get_pkp_kode(db: Session, kode_wilayah: str, kode: str):
    return repo.get_pkp_by_kode(db, kode_wilayah, kode)


def get_pkp_periode(db: Session, kode_wilayah: str, periode: str):
    return repo.get_pkp_by_periode(db, kode_wilayah, periode)


# def get_timeseries(
#     db: Session,
#     kode_wilayah: str,
#     kode: str,
#     start: int | None,
#     end: int | None,
# ):
#     data = repo.query_timeseries(db, kode_wilayah, kode, start, end)
#     return {
#         "kode": kode,
#         "data": [{"periode": d.periode, "nilai": d.nilai} for d in data],
#     }


def get_timeseries(
    db: Session,
    kode_wilayah: str,
    kode: str,
    start: str | None,
    end: str | None,
):
    # Validasi start dan end harus memiliki frequency yang sama
    if start and end:
        try:
            start_tahun, start_freq, start_period = parse_periode(start)
            end_tahun, end_freq, end_period = parse_periode(end)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e),
            )

        if start_freq != end_freq:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="start dan end harus memiliki frekuensi yang sama (M dengan M atau Q dengan Q)",
            )

        if start_tahun > end_tahun or (
            start_tahun == end_tahun and start_period > end_period
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="start tidak boleh lebih besar dari end",
            )

    data = repo.query_timeseries(
        db,
        kode_wilayah,
        kode,
        start,
        end,
    )

    return {
        "kode": kode,
        "data": [{"periode": d.periode, "nilai": d.nilai} for d in data],
    }


def get_indikator_list(db: Session, kode_wilayah: str):
    data = repo.get_indikator_list(db, kode_wilayah)
    return [{"kode": d.kode, "deskripsi": d.deskripsi} for d in data]


def get_latest(db: Session, kode_wilayah: str):
    return repo.get_latest(db, kode_wilayah)


# def get_growth_rate(db: Session, kode_wilayah: str, kode: str, type: str):
#     data = repo.query_timeseries(db, kode_wilayah, kode)

#     if not data:
#         return {"kode": kode, "type": type, "data": []}

#     period_type = data[0].freq  # "M" atau "Q"

#     # 🔥 Mapping transform
#     transform_map = {
#         ("M", "qtoq"): monthly_to_quarterly,
#         ("M", "yony"): monthly_to_quarterly,
#         ("M", "ctoc"): monthly_to_quarterly,
#     }

#     # 🔥 Mapping compute function
#     compute_map = {
#         "qtoq": compute_period_growth,
#         "mtom": compute_period_growth,
#         "yony": compute_yony,
#         "yony_m": compute_yony,
#         "ctoc": compute_ctoc,
#         "ytod": compute_ctoc,
#         "annual": compute_annual,
#     }

#     # default result
#     result = []

#     # 🔥 Step 1: transform data kalau perlu
#     transform_fn = transform_map.get((period_type, type))
#     processed_data = transform_fn(data) if transform_fn else data

#     # 🔥 Step 2: ambil compute function
#     compute_fn = compute_map.get(type)

#     if compute_fn:
#         # special case annual (nggak butuh transform logic tambahan)
#         result = compute_fn(processed_data)

#     return {
#         "kode": kode,
#         "type": type,
#         "data": result,
#     }

VALID_GROWTH_TYPES = {
    "mtom",
    "yony_m",
    "ytod",
    "qtoq",
    "yony",
    "ctoc",
    "annual",
}


def prepare_growth_data(data, growth_type):
    freq = data[0].freq

    if freq == "M":
        if growth_type in {"qtoq", "yony", "ctoc"}:
            return monthly_to_quarterly(data)

        return data

    if freq == "Q":
        return data

    raise ValueError(f"Frequency tidak didukung: {freq}")


def compute_growth(data, growth_type):
    if not data:
        return []

    processed_data = prepare_growth_data(
        data,
        growth_type,
    )

    compute_map = {
        "mtom": compute_period_growth,
        "qtoq": compute_period_growth,
        "yony_m": compute_yony,
        "yony": compute_yony,
        "ytod": compute_ctoc,
        "ctoc": compute_ctoc,
        "annual": compute_annual,
    }

    return compute_map[growth_type](processed_data)


def get_growth_rate(
    db: Session,
    kode_wilayah: str,
    kode: str,
    type: str,
):
    if type not in VALID_GROWTH_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tipe growth tidak dikenali: {type}",
        )

    data = repo.query_timeseries(
        db,
        kode_wilayah,
        kode,
    )

    result = compute_growth(
        data,
        type,
    )

    return {
        "kode": kode,
        "type": type,
        "data": result,
    }


def get_quarter_data(db: Session, kode_wilayah: str, kode: str):
    data = repo.query_timeseries(db, kode_wilayah, kode)
    if not data:
        return {"kode": kode, "data": []}
    # Catatan: tolak dengan 400 Bad Request jika konversi kosong/tidak valid
    konversi = data[0].konversi
    if konversi not in {"SUM", "AVG", "LAST"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Metode konversi tidak dikenali atau kosong: {konversi}",
        )
    result = monthly_to_quarterly(data)
    return {"kode": kode, "data": result}


def get_annual_data(db: Session, kode_wilayah: str, kode: str):
    data = repo.query_timeseries(db, kode_wilayah, kode)
    if not data:
        return {"kode": kode, "data": []}
    konversi = data[0].konversi  # ✅ ambil sekali
    if konversi not in {"SUM", "AVG", "LAST"}: # Catatan: jika konversi bernilai None (NULL) atau tidak dikenali, kembalikan 400 Bad Request
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Metode konversi tidak dikenali atau kosong: {konversi}",
            )
    annual = defaultdict(list)
    # grouping per tahun
    for d in data:
        year = d.periode[:4]
        annual[year].append(d)
    result = []
    for year, items in annual.items():
        values = [d.nilai for d in items]
        if konversi == "SUM":
            nilai = sum(values)
        elif konversi == "AVG":
            nilai = sum(values) / len(values)
        elif konversi == "LAST":
            # ambil periode terakhir dalam tahun
            last_item = sorted(items, key=lambda x: x.periode)[-1]
            nilai = last_item.nilai
        else:
            raise ValueError(f"Metode konversi tidak dikenali: {konversi}")
        result.append({"tahun": year, "nilai": nilai})
    return {"kode": kode, "data": result}


def get_chart_data(db: Session, kode_wilayah: str, kode: str):
    data = repo.query_timeseries(db, kode_wilayah, kode)
    periode = []
    values = []
    for d in data:
        periode.append(d.periode)
        values.append(d.nilai)
    return {"kode": kode, "xAxis": periode, "series": [{"name": kode, "data": values}]}


def get_growth_chart(db: Session, kode_wilayah: str, kode: str, type: str):
    result = get_growth_rate(db, kode_wilayah, kode, type)
    periode = []
    nilai = []
    growth = []
    for row in result["data"]:
        periode.append(row["periode"])
        nilai.append(row["nilai"])
        growth.append(row["growth"])
    return {
        "kode": kode,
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


def get_quarter_chart(db: Session, kode_wilayah: str, kode: str):
    result = get_quarter_data(db, kode_wilayah, kode)
    periode = []
    nilai = []
    for row in result["data"]:
        periode.append(row["periode"])
        nilai.append(row["nilai"])
    return {
        "kode": kode,
        "xAxis": periode,
        "series": [
            {
                "name": "quarter",
                "data": nilai,
            }
        ],
    }


def get_annual_chart(db: Session, kode_wilayah: str, kode: str):
    result = get_annual_data(db, kode_wilayah, kode)
    tahun = []
    nilai = []
    for row in result["data"]:
        tahun.append(row["tahun"])
        nilai.append(row["nilai"])
    return {
        "kode": kode,
        "xAxis": tahun,
        "series": [
            {
                "name": "annual",
                "data": nilai,
            }
        ],
    }


# ==================================================
# Aggregator Service
# ==================================================
def group_by_kode(data):
    grouped = defaultdict(list)

    for row in data:
        grouped[row.kode].append(row)

    return grouped


def build_indicator(data):
    if not data:
        return {}

    first = data[0]

    return {
        "kode": first.kode,
        "deskripsi": first.deskripsi,
        "satuan": first.satuan,
        "freq": first.freq,
        "konversi": first.konversi,
    }


def build_series_data(data):
    return {
        "periods": [d.periode for d in data],
        "data": [d.nilai for d in data],
    }


def build_series(data):
    if not data:
        return {
            "monthly": {
                "periods": [],
                "data": [],
            },
            "quarterly": {
                "periods": [],
                "data": [],
            },
            "yearly": {
                "periods": [],
                "data": [],
            },
        }

    freq = data[0].freq

    if freq == "M":
        quarterly_data = monthly_to_quarterly(data)
        yearly_data = compute_annual(data)

        return {
            "monthly": build_series_data(data),
            "quarterly": {
                "periods": [d["periode"] for d in quarterly_data],
                "data": [d["nilai"] for d in quarterly_data],
            },
            "yearly": {
                "periods": [d["periode"] for d in yearly_data],
                "data": [d["nilai"] for d in yearly_data],
            },
        }

    if freq == "Q":
        yearly_data = compute_annual(data)

        return {
            "monthly": {
                "periods": [],
                "data": [],
            },
            "quarterly": build_series_data(data),
            "yearly": {
                "periods": [d["periode"] for d in yearly_data],
                "data": [d["nilai"] for d in yearly_data],
            },
        }

    raise ValueError(f"Frequency tidak didukung: {freq}")


def build_growth_data(data):
    return {
        "periods": [d["periode"] for d in data],
        "data": [d["growth"] for d in data],
    }


GROWTH_TYPES = (
    "mtom",
    "yony_m",
    "ytod",
    "qtoq",
    "yony",
    "ctoc",
    "annual",
)


# def build_growth(
#     db: Session,
#     kode_wilayah: str,
#     kode: str,
# ):
#     result = {}

#     for growth_type in GROWTH_TYPES:
#         growth_data = get_growth_rate(
#             db,
#             kode_wilayah,
#             kode,
#             growth_type,
#         )

#         result[growth_type] = build_growth_data(growth_data["data"])

#     return result


def build_growth(data):
    result = {}

    for growth_type in GROWTH_TYPES:
        growth_data = compute_growth(
            data,
            growth_type,
        )

        result[growth_type] = build_growth_data(growth_data)

    return result


def get_aggregated_data(
    db: Session,
    kode_wilayah: str,
):
    import time

    start = time.perf_counter()

    data = repo.filter_pkp(
        db,
        kode_wilayah=kode_wilayah,
    )

    print(
        "DB:",
        time.perf_counter() - start,
    )

    if not data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data PKP tidak ditemukan",
        )

    start = time.perf_counter()

    grouped = group_by_kode(data)

    print(
        "GROUP:",
        time.perf_counter() - start,
    )

    result = {}

    start = time.perf_counter()

    for kode, rows in grouped.items():
        # Catatan: lewati indikator yang konversi-nya kosong (None) pada endpoint /aggregated agar indikator lain yang valid tetap tampil (200 OK)
        if not rows or rows[0].konversi not in {"SUM", "AVG", "LAST"}:
            continue

        result[kode] = {
            "indikator": build_indicator(rows),
            "series": build_series(rows),
            # "growth": build_growth(
            #     db,
            #     kode_wilayah,
            #     kode,
            # ),
            "growth": build_growth(rows),
        }

    print(
        "CALC:",
        time.perf_counter() - start,
    )

    return {
        "data": result,
    }


# Catatan: daftar kolom wajib dan nama sheet sesuai struktur file Excel modul PKP ('Bulanan')
REQUIRED_COLUMNS = {"Kode", "Deskripsi", "Satuan", "Konversi"}
TARGET_SHEETS = ["Bulanan"]


# Catatan: menggantikan fungsi upsert single-object menjadi pemrosesan batch file Excel
# dengan mempertahankan validasi schema (PkpCreate) dan transaksi atomik (commit/rollback)
async def upsert_pkp_from_file(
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
                id_vars=["Kode", "Deskripsi", "Satuan", "Konversi"],
                var_name="periode",
                value_name="nilai",
            )

            for idx, row in df_long.iterrows():
                # Catatan: seluruh akses kolom Series 'row' menggunakan satu kurung siku [...]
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

                # Catatan: sel Konversi yang kosong (NaN) dibiarkan None (null) tanpa default ke 'AVG'
                raw_konversi = row["Konversi"]
                konversi_val = (
                    None
                    if pd.isna(raw_konversi) or not str(raw_konversi).strip()
                    else str(raw_konversi).strip()
                )

                # Catatan: mendaur ulang validator PkpCreate agar aturan validasi tiap field tetap konsisten
                try:
                    validated = PkpCreate(
                        kode_wilayah=kode_wilayah,
                        kode=str(row["Kode"]).strip(),
                        deskripsi=str(row["Deskripsi"]).strip(),
                        satuan=str(row["Satuan"]).strip(),
                        konversi=konversi_val,
                        periode=str(row["periode"]).strip(),
                        nilai=nilai_val,
                    )
                except ValidationError as ve:
                    # Catatan: gunakan ve.errors() sesuai method standar ValidationError di Pydantic v2
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Validasi gagal pada sheet '{sheet}' (kode={row['Kode']}, periode={row['periode']}): {ve.errors()}",
                    )

                tahun, freq, period = parse_periode(validated.periode)
                record = Pkp(
                    kode_wilayah=validated.kode_wilayah,
                    kode=validated.kode,
                    deskripsi=validated.deskripsi,
                    satuan=validated.satuan,
                    konversi=validated.konversi.value if validated.konversi else None,
                    tahun=tahun,
                    freq=freq,
                    period=period,
                    nilai=validated.nilai,
                )

                action = repo.upsert_pkp(db, record)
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
            detail=f"Gagal memproses upsert file PKP: {str(e)}",
        )

    return {
        "message": "Proses upsert file PKP selesai",
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "total_processed": inserted + updated + skipped,
    }


def delete_pkp(
    db: Session,
    kode_wilayah: str,
    kode: str,
    periode: str,
):
    try:
        tahun, freq, period = parse_periode(periode)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    existing = repo.get_pkp_unique(db, kode_wilayah, kode, tahun, freq, period)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data PKP dengan kombinasi kode_wilayah, kode, dan periode tersebut tidak ditemukan.",
        )

    repo.delete_pkp(db, existing)
    return {
        "message": "Data PKP berhasil dihapus",
        "kode_wilayah": kode_wilayah,
        "kode": kode,
        "periode": periode,
    }
