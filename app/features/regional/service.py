from collections import defaultdict

from sqlalchemy import and_, func, or_, select

from app.features.nasional.service import cached, rows_for_calculation, window
from app.features.pkrt import service as pkrt
from app.models.pdb import Pdb
from app.models.pkrt import Pkrt
from app.services.timeseries import compute_annual, compute_ctoc, compute_period_growth, compute_yony

PREVIEW_LENGTHS = {"monthly": 12, "quarterly": 4, "yearly": 2}
GROWTH_FREQUENCIES = {
    "mtom": "monthly", "yony_m": "monthly", "ytod": "monthly",
    "qtoq": "quarterly", "yony": "quarterly", "ctoc": "quarterly", "annual": "yearly",
}
PDB_GROWTH = {
    "qtoq": compute_period_growth, "yony": compute_yony,
    "ctoc": compute_ctoc, "annual": compute_annual,
}


def chart_series(periods, data, limit=None):
    if not periods:
        return {"periods": [], "data": []}
    clean = window(periods, data, limit or len(periods))
    return {"periods": clean["periods"], "data": clean["values"]}


def pkrt_entry(rows, preview=False):
    rows = rows_for_calculation(rows)
    first = rows[0]
    series = {
        frequency: chart_series(values["periods"], values["data"], PREVIEW_LENGTHS[frequency] if preview else None)
        for frequency, values in pkrt.build_series(rows).items()
    }
    growth = {}
    for method, frequency in GROWTH_FREQUENCIES.items():
        if frequency == "monthly" and first.freq != "M":
            continue
        points = pkrt.compute_growth(rows, method)
        growth[method] = chart_series(
            [point["periode"] for point in points],
            [point["growth"] for point in points],
            PREVIEW_LENGTHS[frequency] if preview else None,
        )
    return {"indikator": pkrt.build_indicator(rows), "series": series, "growth": growth}


def grouped_pkrt(db, regions, codes=(), full_codes=()):
    filters = [Pkrt.kode_wilayah.in_(regions)]
    if codes:
        filters.append(Pkrt.kode.in_(codes))
    statement = select(Pkrt).where(*filters)
    if full_codes:
        bounds = (
            select(Pkrt.kode_wilayah, Pkrt.kode, func.max(Pkrt.tahun).label("latest"))
            .where(*filters)
            .group_by(Pkrt.kode_wilayah, Pkrt.kode)
            .subquery()
        )
        statement = statement.join(bounds, and_(
            Pkrt.kode_wilayah == bounds.c.kode_wilayah,
            Pkrt.kode == bounds.c.kode,
        )).where(or_(Pkrt.kode.in_(full_codes), Pkrt.tahun >= bounds.c.latest - 2))
    grouped = {region: defaultdict(list) for region in regions}
    for row in db.scalars(statement.order_by(Pkrt.kode_wilayah, Pkrt.tahun, Pkrt.period, Pkrt.id)):
        grouped[row.kode_wilayah][row.kode].append(row)
    return grouped


def build_overview(db, regions):
    # Preserve the first indicator encountered in the configured province order.
    first = (
        select(
            Pkrt.kode_wilayah, Pkrt.kode,
            func.row_number().over(
                partition_by=Pkrt.kode_wilayah,
                order_by=(Pkrt.tahun, Pkrt.period, Pkrt.id),
            ).label("position"),
        )
        .where(Pkrt.kode_wilayah.in_(regions))
        .subquery()
    )
    first_by_region = dict(db.execute(select(first.c.kode_wilayah, first.c.kode).where(first.c.position == 1)).all())
    primary = db.scalar(
        select(Pkrt.kode).where(Pkrt.kode_wilayah.in_(regions), Pkrt.kode == "MVKK").limit(1)
    ) or next((first_by_region[region] for region in regions if region in first_by_region), None)
    if primary is None:
        return {"primary": None, "regions": {}}
    grouped = grouped_pkrt(db, regions, full_codes=(primary,))
    return {
        "primary": primary,
        "regions": {
            region: {code: pkrt_entry(rows, preview=code != primary) for code, rows in entries.items()}
            for region, entries in grouped.items()
        },
    }


def pkrt_overview(db, regions):
    return cached(("regional-pkrt-overview", regions), lambda: build_overview(db, regions))


def pkrt_series(db, regions, codes):
    def build():
        grouped = grouped_pkrt(db, regions, codes=codes)
        return {"regions": {
            region: {code: pkrt_entry(rows) for code, rows in entries.items()}
            for region, entries in grouped.items()
        }}
    return cached(("regional-pkrt-series", regions, codes), build)


def build_pdb(db, regions, code, measure, aggregation, method):
    jenis = "ADHK" if measure == "pertumbuhan" else "ADHB"
    statement = (
        select(Pdb)
        .where(Pdb.kode_wilayah.in_(regions), Pdb.kode == code, Pdb.jenis == jenis)
        .order_by(Pdb.kode_wilayah, Pdb.tahun, Pdb.period)
    )
    grouped = {region: [] for region in regions}
    for row in db.scalars(statement):
        grouped[row.kode_wilayah].append(row)

    result = {}
    for region, rows in grouped.items():
        if not rows:
            result[region] = chart_series([], [])
        elif measure == "pertumbuhan":
            growth_method = "annual" if aggregation == "yearly" else method
            points = PDB_GROWTH[growth_method](rows_for_calculation(rows))
            result[region] = chart_series([point["periode"] for point in points], [point["growth"] for point in points])
        elif aggregation == "yearly":
            annual = defaultdict(float)
            for row in rows:
                annual[str(row.tahun)] += row.nilai if row.nilai is not None else float("nan")
            result[region] = chart_series(list(annual), list(annual.values()))
        else:
            result[region] = chart_series([row.periode for row in rows], [row.nilai for row in rows])
    return {"regions": result}


def pkrt_pdb(db, regions, code, measure, aggregation, method):
    key = ("regional-pkrt-pdb", regions, code, measure, aggregation, method)
    return cached(key, lambda: build_pdb(db, regions, code, measure, aggregation, method))
