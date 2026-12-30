from collections import OrderedDict, defaultdict
from math import isfinite
from threading import Lock
from time import monotonic
from types import SimpleNamespace

from fastapi import HTTPException
from sqlalchemy import and_, case, func, select

from app.features.eksim import service as eksim_service
from app.features.master_wilayah import service as wilayah_service
from app.features.pdb import repository as pdb_repository
from app.features.pkp import service as pkp_service
from app.features.pkrt import service as pkrt_service
from app.features.pmtb import service as pmtb_service
from app.models.eksim import Eksim
from app.models.pdb import Pdb
from app.models.pkp import Pkp
from app.models.pkrt import Pkrt
from app.models.pmtb import Pmtb
from app.services.timeseries import (
    compute_annual,
    compute_ctoc,
    compute_period_growth,
    compute_yony,
    monthly_to_quarterly,
)

SOURCES = {
    "pkrt": (Pkrt, pkrt_service),
    "pkp": (Pkp, pkp_service),
    "pmtb": (Pmtb, pmtb_service),
    "eksim": (Eksim, eksim_service),
}
COMPONENT_SOURCES = {
    10000: "pkrt", 20000: None, 30000: "pkp", 40000: "pmtb",
    50000: None, 60000: "eksim", 70000: "eksim", 80000: None, 90000: None,
}
FREQUENCIES = {"monthly": 12, "quarterly": 4, "yearly": 1}
GROWTH = {
    "monthly": ("mtom", "yony_m", "ytod"),
    "quarterly": ("qtoq", "yony", "ctoc"),
    "yearly": ("annual",),
}
PDB_GROWTH = {
    "qtoq": compute_period_growth,
    "yony": compute_yony,
    "ctoc": compute_ctoc,
    "annual": compute_annual,
}
CACHE_SECONDS = 60
CACHE_ENTRIES = 128
cache = OrderedDict()
cache_lock = Lock()


def cached(key, build):
    with cache_lock:
        entry = cache.get(key)
        if entry and entry[0] > monotonic():
            cache.move_to_end(key)
            return entry[1]
    payload = build()
    with cache_lock:
        cache[key] = (monotonic() + CACHE_SECONDS, payload)
        cache.move_to_end(key)
        while len(cache) > CACHE_ENTRIES:
            cache.popitem(last=False)
    return payload


def fetch_rows(db, model, wilayah, years, codes=(), primary=None, jenis=None):
    filters = [model.kode_wilayah == wilayah]
    if codes:
        filters.append(model.kode.in_(codes))
    if jenis:
        filters.append(model.jenis == jenis)

    # One additional calendar year supplies complete previous-year comparisons.
    latest = (
        select(model.kode.label("kode"), func.max(model.tahun).label("tahun"))
        .where(*filters)
        .group_by(model.kode)
        .subquery()
    )
    lookback = years if primary is None else case((model.kode == primary, years), else_=2)
    statement = (
        select(model)
        .join(latest, and_(model.kode == latest.c.kode, model.tahun >= latest.c.tahun - lookback))
        .where(*filters)
        .order_by(model.kode, model.tahun, model.period)
    )
    grouped = defaultdict(list)
    for row in db.scalars(statement):
        grouped[row.kode].append(row)
    return grouped


def window(periods, values, limit):
    return {
        "periods": periods[-limit:],
        "values": [
            value if value is not None and isfinite(value) else None
            for value in values[-limit:]
        ],
    }


def raw_window(rows, limit):
    return window([row.periode for row in rows], [row.nilai for row in rows], limit)


def rows_for_calculation(rows):
    return [
        row if row.nilai is not None else SimpleNamespace(
            periode=row.periode, nilai=float("nan"), tahun=row.tahun,
            freq=row.freq, period=row.period, konversi=row.konversi,
        )
        for row in rows
    ]


def annual_values(rows, conversion):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row.tahun].append(row.nilai)
    values = []
    for entries in grouped.values():
        if conversion == "LAST":
            values.append(entries[-1])
        elif conversion in ("SUM", "AVG") and all(value is not None for value in entries):
            total = sum(entries)
            values.append(total / len(entries) if conversion == "AVG" else total)
        else:
            values.append(None)
    return [str(year) for year in grouped], values


def calculated_window(rows, field, limit):
    return window([row["periode"] for row in rows], [row[field] for row in rows], limit)


def dynamic_dataset(source, rows, years, preview=False):
    first = rows[0]
    calculators = SOURCES[source][1]
    conversion_supported = first.konversi in ("SUM", "AVG", "LAST")
    calculation_rows = rows_for_calculation(rows)
    quarterly = (
        monthly_to_quarterly(calculation_rows)
        if first.freq == "Q" or (first.freq == "M" and conversion_supported)
        else []
    )
    years_axis, annual = annual_values(rows, "LAST" if first.freq in ("Y", "A") else first.konversi)
    limits = {frequency: count * years for frequency, count in FREQUENCIES.items()}
    mini = {frequency: min(limit, 12) for frequency, limit in limits.items()}
    initial = {"M": "monthly", "Q": "quarterly"}.get(first.freq, "yearly")
    values = {
        "monthly": raw_window(rows if first.freq == "M" else [], mini["monthly"] if preview else limits["monthly"]),
        "quarterly": calculated_window(quarterly, "nilai", mini["quarterly"] if preview else limits["quarterly"]),
        "yearly": window(years_axis, annual, limits["yearly"]),
    }
    growth = {}
    for frequency, methods in GROWTH.items():
        if (frequency == "monthly" and first.freq != "M") or first.freq not in ("M", "Q"):
            continue
        if not conversion_supported and (frequency == "yearly" or (frequency == "quarterly" and first.freq == "M")):
            continue
        for method in methods:
            calculated = calculators.compute_growth(calculation_rows, method)
            growth[method] = calculated_window(calculated, "growth", mini[frequency] if preview else limits[frequency])
    return {
        "source": source, "kode": first.kode, "deskripsi": first.deskripsi,
        "satuan": first.satuan, "freq": first.freq, "konversi": first.konversi,
        "initialFrequency": initial, "preview": preview, "series": values, "growth": growth,
    }


def pdb_dataset(db, wilayah, code, years, measure):
    jenis = "ADHB" if measure == "nilai" else "ADHK"
    rows = fetch_rows(db, Pdb, wilayah, years, (code,), jenis=jenis).get(code, [])
    if not rows:
        return None
    first = rows[0]
    annual_periods, annual = annual_values(rows, "SUM")
    growth = {}
    if measure == "pertumbuhan" and first.freq in ("M", "Q"):
        calculation_rows = rows_for_calculation(rows)
        for method, calculate in PDB_GROWTH.items():
            limit = years if method == "annual" else years * 4
            growth[method] = calculated_window(calculate(calculation_rows), "growth", limit)
    quarterly = [row for row in rows if row.freq == "Q"]
    return {
        "source": "pdb", "kode": code, "deskripsi": first.deskripsi,
        "satuan": first.satuan, "freq": first.freq, "konversi": first.konversi,
        "jenis": jenis, "initialFrequency": "quarterly" if quarterly else "yearly", "preview": False,
        "series": {
            "quarterly": raw_window(quarterly, years * 4),
            "yearly": window(annual_periods, annual, years),
        },
        "growth": growth,
    }


def build_cards(db, source, wilayah, years):
    model = SOURCES[source][0]
    primary = db.scalar(select(func.min(model.kode)).where(model.kode_wilayah == wilayah))
    if primary is None:
        return []
    grouped = fetch_rows(db, model, wilayah, years, primary=primary)
    return [
        dynamic_dataset(source, rows, years if code == primary else 1, preview=code != primary)
        for code, rows in grouped.items()
    ]


def build_dashboard(db, wilayah, component, years):
    catalog = cached(("catalog",), lambda: [
        {"kode": code, "deskripsi": description}
        for code, description in pdb_repository.get_indikator_list(db, "00")
    ])
    provinces = cached(("provinces",), lambda: [
        {"kode_wilayah": row.kode_wilayah, "nama_wilayah": row.nama_wilayah}
        for row in wilayah_service.get_master_wilayah(db, level="PROVINSI")
    ])
    if component is None and catalog:
        component = catalog[0]["kode"]

    source = None
    for item in catalog:
        code = item["kode"]
        if code in COMPONENT_SOURCES:
            source = COMPONENT_SOURCES[code]
        if code == component:
            break
    else:
        source = None

    cards = cached(
        ("cards", source, wilayah, years),
        lambda: build_cards(db, source, wilayah, years),
    ) if source else []
    return {
        "context": {"wilayah": wilayah, "komponen": component, "source": source},
        "components": catalog,
        "provinces": provinces,
        "cards": cards,
        "pdbChart": pdb_dataset(db, wilayah, component, years, "nilai") if component is not None else None,
    }


def dashboard(db, wilayah, component, years):
    return cached(
        ("dashboard", wilayah, component, years),
        lambda: build_dashboard(db, wilayah, component, years),
    )


def series(db, wilayah, source, codes, years, measure):
    def build():
        if source == "pdb":
            if any(not code.isascii() or not code.isdecimal() or len(code) > 9 for code in codes):
                raise HTTPException(422, "Kode komponen PDB tidak valid")
            datasets = [pdb_dataset(db, wilayah, int(code), years, measure) for code in codes]
            return {"datasets": [dataset for dataset in datasets if dataset is not None]}
        model = SOURCES[source][0]
        grouped = fetch_rows(db, model, wilayah, years, codes=codes)
        return {"datasets": [dynamic_dataset(source, rows, years) for rows in grouped.values()]}

    return cached(("series", wilayah, source, codes, years, measure), build)
