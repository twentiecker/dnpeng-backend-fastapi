from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from xml.etree.ElementTree import ParseError, iterparse
from zipfile import BadZipFile

import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils.cell import coordinate_to_tuple, get_column_letter
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.xml.constants import SHEET_MAIN_NS

MONTH_MAP = {
    "JAN": 1,
    "FEB": 2,
    "MAR": 3,
    "APR": 4,
    "MEI": 5,
    "JUN": 6,
    "JUL": 7,
    "AGU": 8,
    "SEP": 9,
    "OKT": 10,
    "NOV": 11,
    "DES": 12,
}


INTEGER_COLUMNS = ("NO", "JUMLAH DATA", "JUMLAH DATUM", "TAHUN")
CATEGORY_COLUMN = "INTERNAL/EXTERNAL"
CATEGORY_LABELS = {"internal": "Internal", "eksternal": "Eksternal"}
TEXT_LIMITS = {"KOMPONEN": 100, "PJK/ NERACA": 30}
REQUIRED_COLUMNS = ("KOMPONEN", "NAMA DATA", CATEGORY_COLUMN, *INTEGER_COLUMNS, "FREQ")
FREQUENCIES = {"MONTHLY", "QUARTERLY", "ANNUAL"}
MONTHLY_VALUE_SCALE = Decimal("0.01")
MONTHLY_VALUE_LIMIT = Decimal("1e18")
MONTHLY_VALUE_RANGE_ERROR = (
    "Nilai melebihi batas penyimpanan setelah dibulatkan ke 2 angka desimal. "
    "Maksimal 18 digit sebelum desimal."
)
TEMPLATE_COLUMNS = set(REQUIRED_COLUMNS) | MONTH_MAP.keys() | TEXT_LIMITS.keys() | {
    "PENANGGUNG JAWAB DATA", "KETERANGAN",
}


class MonitoringExcelError(ValueError):
    def __init__(self, message, errors=None, *, status_code=422):
        super().__init__(message)
        self.errors = errors or []
        self.status_code = status_code


def excel_issue(row, column, message):
    return {"row": row, "column": column, "message": message}


def excel_number(value):
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def normalize_internal_external(value: str | None) -> str:
    label = value.strip() if value is not None else ""
    if not label:
        raise ValueError("Wajib diisi dengan Internal atau Eksternal.")
    if len(label) > 30:
        raise ValueError("Maksimal 30 karakter.")
    category = CATEGORY_LABELS.get(label.casefold())
    if category is None:
        raise ValueError("Gunakan Internal atau Eksternal.")
    return category


def round_monitoring_value(value: Decimal) -> Decimal:
    # Check the magnitude before quantizing numbers with very large exponents.
    if value.copy_abs() >= MONTHLY_VALUE_LIMIT:
        raise ValueError(MONTHLY_VALUE_RANGE_ERROR)
    rounded = value.quantize(MONTHLY_VALUE_SCALE, rounding=ROUND_HALF_UP)
    if rounded.copy_abs() >= MONTHLY_VALUE_LIMIT:
        raise ValueError(MONTHLY_VALUE_RANGE_ERROR)
    return rounded


def _uncalculated_formula_cells(worksheet):
    ns = f"{{{SHEET_MAIN_NS}}}"
    missing = set()
    row_number = 0
    # The data-only reader exposes both an empty cell and a missing formula result as None.
    with worksheet._get_source() as source:
        for _, row in iterparse(source, events=("end",)):
            if row.tag != f"{ns}row":
                continue

            row_number = int(row.get("r", row_number + 1))
            column = 0
            for cell in row.iterfind(f"{ns}c"):
                address = cell.get("r")
                column = coordinate_to_tuple(address)[1] if address else column + 1
                if cell.find(f"{ns}f") is None:
                    continue

                cached = cell.find(f"{ns}v")
                # An empty cached string is a valid result.
                if cached is None or (cached.text is None and cell.get("t") != "str"):
                    missing.add(address or f"{get_column_letter(column)}{row_number}")
            row.clear()
    return missing


def parse_monitoring_excel(file, filename: str, uploaded_by: str):
    try:
        workbook = load_workbook(file, read_only=True, data_only=True, keep_links=False)
        try:
            worksheet = workbook.worksheets[0]
            worksheet.reset_dimensions()
            sheet = pd.DataFrame(
                [float("nan") if value is None or value == "" else value for value in row]
                for row in worksheet.values
            )
            uncalculated_cells = _uncalculated_formula_cells(worksheet)
        finally:
            workbook.close()
    except (
        BadZipFile, InvalidFileException, ParseError, ValueError, KeyError, OSError, IndexError
    ) as exc:
        raise MonitoringExcelError(
            "File tidak dapat dibaca sebagai workbook .xlsx. Simpan ulang menggunakan template Monitoring."
        ) from exc

    if sheet.empty:
        raise MonitoringExcelError("Sheet pertama kosong.")

    headers = sheet.iloc[0].map(lambda value: str(value).strip().upper())
    column_letters = {
        name: get_column_letter(index) for index, name in enumerate(headers, start=1)
    }
    months = [
        (name, month) for name, month in MONTH_MAP.items() if name in headers.values
    ]
    errors = [
        excel_issue(1, name, "Kolom wajib tidak ditemukan.")
        for name in REQUIRED_COLUMNS
        if name not in headers.values
    ]
    errors.extend(
        excel_issue(1, name, "Nama kolom muncul lebih dari sekali.")
        for name in dict.fromkeys(headers[headers.duplicated()])
        if name in TEMPLATE_COLUMNS
    )
    if not months:
        errors.append(
            excel_issue(1, None, "Sertakan minimal satu kolom bulan, dari JAN hingga DES.")
        )
    if errors:
        raise MonitoringExcelError("Header template Monitoring tidak valid.", errors)

    data = sheet.iloc[1:].copy()
    data.columns = headers
    data = data.dropna(how="all")
    data = data[data["KOMPONEN"] != "KOMPONEN"]
    data["KOMPONEN"] = data["KOMPONEN"].ffill()
    if data.empty:
        raise MonitoringExcelError("Sheet pertama tidak berisi baris data Monitoring.")

    rows = []
    seen = {}
    for index, row in data.iterrows():
        line = index + 1
        issue_count = len(errors)
        for column in ("KOMPONEN", "NAMA DATA"):
            if pd.isna(row[column]) or not str(row[column]).strip():
                errors.append(excel_issue(line, column, "Wajib diisi."))
        for column, limit in TEXT_LIMITS.items():
            if column in row and not pd.isna(row[column]) and len(str(row[column])) > limit:
                errors.append(excel_issue(line, column, f"Maksimal {limit} karakter."))
        category = None
        raw_category = row[CATEGORY_COLUMN]
        try:
            category = normalize_internal_external(
                None if pd.isna(raw_category) else str(raw_category)
            )
        except ValueError as exc:
            errors.append(excel_issue(line, CATEGORY_COLUMN, str(exc)))

        integers = {}
        for column in INTEGER_COLUMNS:
            number = excel_number(row[column])
            if (
                number is None
                or number != number.to_integral_value()
                or not -(2**31) <= number < 2**31
            ):
                errors.append(excel_issue(line, column, "Harus berupa bilangan bulat yang valid."))
            elif column == "TAHUN" and not 1 <= number <= 9999:
                errors.append(excel_issue(line, column, "Tahun harus berada dalam rentang 1–9999."))
            else:
                integers[column] = int(number)

        freq = str(row["FREQ"]).strip().upper()
        if freq not in FREQUENCIES:
            errors.append(excel_issue(line, "FREQ", "Gunakan MONTHLY, QUARTERLY, atau ANNUAL."))

        if "NO" in integers and "TAHUN" in integers and not pd.isna(row["KOMPONEN"]):
            key = (row["KOMPONEN"], integers["NO"], integers["TAHUN"])
            if key in seen:
                message = f"Kombinasi KOMPONEN, NO, dan TAHUN sudah ada pada baris {seen[key]}."
                errors.append(excel_issue(line, "NO", message))
            else:
                seen[key] = line

        values = {}
        for column, month in months:
            if f"{column_letters[column]}{line}" in uncalculated_cells:
                errors.append(
                    excel_issue(line, column, "Hasil rumus belum tersimpan. Hitung ulang di Excel lalu simpan file.")
                )
                continue

            raw = row[column]
            number = Decimal(0) if pd.isna(raw) else excel_number(raw)
            if number is None:
                message = "Harus berupa angka yang valid atau dibiarkan kosong."
                errors.append(excel_issue(line, column, message))
                continue

            try:
                values[month] = round_monitoring_value(number)
            except ValueError as exc:
                errors.append(excel_issue(line, column, str(exc)))

        if len(errors) != issue_count:
            continue

        metadata = {
            "komponen": row["KOMPONEN"],
            "no": integers["NO"],
            "nama_data": row["NAMA DATA"],
            "internal_external": category,
            "pjk_neraca": row.get("PJK/ NERACA"),
            "penanggung_jawab": row.get("PENANGGUNG JAWAB DATA"),
            "jumlah_data": integers["JUMLAH DATA"],
            "jumlah_datum": integers["JUMLAH DATUM"],
            "tahun": integers["TAHUN"],
            "freq": freq,
            "keterangan": row.get("KETERANGAN"),
            "source_file": filename,
            "uploaded_by": uploaded_by,
        }
        rows.extend(
            {**metadata, "bulan": month, "nilai": value}
            for month, value in values.items()
        )

    if errors:
        raise MonitoringExcelError("Periksa baris dan kolom yang ditandai pada file Monitoring.", errors)
    return rows


def build_monitoring_progress_query(group_by_cols: list[str], triwulan=None, tahun=None):

    cols = ", ".join(group_by_cols)

    # COALESCE select
    select_cols = ",\n".join([f"COALESCE(t.{c}, m.{c}) AS {c}" for c in group_by_cols])

    # JOIN condition
    join_cond = "\nAND ".join([f"t.{c} = m.{c}" for c in group_by_cols])

    # =========================
    # DINAMIS WHERE
    # =========================

    conditions = []
    if tahun is not None:
        conditions.append("tahun = :tahun")
    if triwulan is not None:
        conditions.append("bulan BETWEEN :bulan_awal AND :bulan_akhir")
        conditions.append("(LOWER(freq) <> 'annual' OR COALESCE(nilai, 0) > 0)")
    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

    # ORDER BY
    order_by = ", ".join(group_by_cols)

    # =========================
    # DINAMIS DISTINCT
    # =========================

    # kolom default target
    target_base_cols = [
        "nama_data",
        "internal_external",
        "pjk_neraca",
        "penanggung_jawab",
        "jumlah_data",
        "jumlah_datum",
        "tahun",
        "freq",
    ]

    # kolom default masuk
    masuk_base_cols = [
        "nama_data",
        "internal_external",
        "pjk_neraca",
        "penanggung_jawab",
        "jumlah_data",
        "jumlah_datum",
        "tahun",
        "bulan",
        "nilai",
        "freq",
    ]

    # gabungkan group_by_cols + base_cols
    # dict.fromkeys = hilangkan duplicate tapi urutan tetap
    target_distinct_cols = ",\n            ".join(
        dict.fromkeys(group_by_cols + target_base_cols)
    )

    masuk_distinct_cols = ",\n            ".join(
        dict.fromkeys(group_by_cols + masuk_base_cols)
    )

    query = f"""
WITH target AS (
    SELECT {cols},
           SUM(jumlah_datum) AS jumlah_target
    FROM (
        SELECT DISTINCT
            {target_distinct_cols}
        FROM monitoring
        {where_clause}
    ) t
    GROUP BY {cols}
),

masuk AS (
    SELECT {cols},
           SUM(nilai) AS jumlah_data_masuk
    FROM (
        SELECT DISTINCT
            {masuk_distinct_cols}
        FROM monitoring
        {where_clause}
    ) t
    GROUP BY {cols}
)

SELECT
    {select_cols},
    t.jumlah_target,
    m.jumlah_data_masuk,

    ROUND(
        100.0 * m.jumlah_data_masuk / NULLIF(t.jumlah_target,0),
        2
    ) AS progress_persen

FROM target t
FULL OUTER JOIN masuk m
ON {join_cond}

ORDER BY {order_by}
"""
    return query


# ALLOWED_COLS = {
#     "komponen",
#     "nama_data",
#     "internal_external",
#     "pjk_neraca",
#     "penanggung_jawab",
#     "tahun",
#     "triwulan",
#     "freq",
# }


# def build_monitoring_progress_query(group_by_cols: list[str], triwulan=None):
#     if not group_by_cols:
#         raise ValueError("group_by_cols tidak boleh kosong")
#     bad = [c for c in group_by_cols if c not in ALLOWED_COLS]
#     if bad:
#         raise ValueError(f"Kolom tidak diizinkan: {bad}")
#     if triwulan not in (None, 1, 2, 3, 4):
#         raise ValueError("triwulan harus 1-4 atau None")

#     cols = ", ".join(group_by_cols)

#     # kunci identitas data: kolom group-by + nama_data + tahun + triwulan
#     key_cols = ", ".join(
#         dict.fromkeys(group_by_cols + ["nama_data", "tahun", "triwulan"])
#     )

#     tw_filter = f"WHERE triwulan = {triwulan}" if triwulan else ""

#     return f"""
# WITH base AS (
#     SELECT *,
#            CEIL(bulan / 3.0)::int AS triwulan,
#            (LOWER(freq) = 'annual') AS is_annual
#     FROM monitoring
# ),

# -- 1 baris per (data, bulan): data kembar antar komponen dilebur
# bulanan AS (
#     SELECT {key_cols},
#            bulan,
#            BOOL_OR(is_annual) AS is_annual,
#            MAX(jumlah_datum)  AS jumlah_datum,
#            MAX(nilai)         AS nilai
#     FROM base
#     {tw_filter}
#     GROUP BY {key_cols}, bulan
# ),

# -- 1 baris per (data, triwulan); annual tanpa nilai di TW itu dikeluarkan
# per_tw AS (
#     SELECT {key_cols},
#            MAX(jumlah_datum) AS jumlah_datum,
#            SUM(nilai)        AS nilai_tw
#     FROM bulanan
#     GROUP BY {key_cols}
#     HAVING NOT BOOL_OR(is_annual) OR SUM(nilai) > 0
# )

# SELECT
#     {cols},
#     SUM(jumlah_datum) AS jumlah_target,
#     SUM(nilai_tw)     AS jumlah_data_masuk,
#     ROUND(100.0 * SUM(nilai_tw) / NULLIF(SUM(jumlah_datum), 0), 2) AS progress_persen
# FROM per_tw
# GROUP BY {cols}
# ORDER BY {cols}
# """


def format_chart_data(rows, group_by_cols):
    labels = []
    values = []

    for row in rows:

        # gabungkan multi group jadi label
        label = " - ".join(str(row[col]) for col in group_by_cols)

        labels.append(label)
        values.append(float(row["progress_persen"] or 0))

    return {"labels": labels, "datasets": [{"label": "Progress %", "data": values}]}
