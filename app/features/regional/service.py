from collections import defaultdict

from sqlalchemy import and_, func, or_, select

from app.features.nasional.service import cached, rows_for_calculation, window
from app.features.nasional.service import SOURCES

from app.models.pdb import Pdb
from app.services.timeseries import compute_annual, compute_ctoc, compute_period_growth, compute_yony

PRIMARY_CODES = {"pkrt": "MVKK", "pkp": "Q52-Barang", "pmtb": "QPMA"}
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


def indicator_entry(calculator, rows, preview=False):
    rows = rows_for_calculation(rows)
    first = rows[0]
    series = {
        frequency: chart_series(values["periods"], values["data"], PREVIEW_LENGTHS[frequency] if preview else None)
        for frequency, values in calculator.build_series(rows).items()
    }
    growth = {}
    for method, frequency in GROWTH_FREQUENCIES.items():
        if frequency == "monthly" and first.freq != "M":
            continue
        points = calculator.compute_growth(rows, method)
        growth[method] = chart_series(
            [point["periode"] for point in points],
            [point["growth"] for point in points],
            PREVIEW_LENGTHS[frequency] if preview else None,
        )
    return {"indikator": calculator.build_indicator(rows), "series": series, "growth": growth}


def grouped_indicators(db, model, regions, codes=(), full_codes=None):
    filters = [model.kode_wilayah.in_(regions)]
    if codes:
        filters.append(model.kode.in_(codes))
    statement = select(model).where(*filters)
    if full_codes is not None:
        bounds = (
            select(model.kode_wilayah, model.kode, func.max(model.tahun).label("latest"))
            .where(*filters)
            .group_by(model.kode_wilayah, model.kode)
            .subquery()
        )
        statement = statement.join(bounds, and_(
            model.kode_wilayah == bounds.c.kode_wilayah,
            model.kode == bounds.c.kode,
        )).where(or_(model.kode.in_(full_codes), model.tahun >= bounds.c.latest - 2))
    grouped = {region: defaultdict(list) for region in regions}
    for row in db.scalars(statement.order_by(model.kode_wilayah, model.tahun, model.period, model.id)):
        grouped[row.kode_wilayah][row.kode].append(row)
    return grouped


def build_overview(db, source, regions, snapshot=False):
    model, calculator = SOURCES[source]
    # Preserve the first indicator encountered in the configured province order.
    first = (
        select(
            model.kode_wilayah, model.kode,
            func.row_number().over(
                partition_by=model.kode_wilayah,
                order_by=(model.tahun, model.period, model.id),
            ).label("position"),
        )
        .where(model.kode_wilayah.in_(regions))
        .subquery()
    )
    first_by_region = dict(db.execute(select(first.c.kode_wilayah, first.c.kode).where(first.c.position == 1)).all())
    primary = db.scalar(
        select(model.kode).where(model.kode_wilayah.in_(regions), model.kode == PRIMARY_CODES[source]).limit(1)
    ) or next((first_by_region[region] for region in regions if region in first_by_region), None)
    if primary is None:
        return {"primary": None, "regions": {}}
    grouped = grouped_indicators(db, model, regions, full_codes=() if snapshot else (primary,))
    return {
        "primary": primary,
        "regions": {
            region: {code: indicator_entry(calculator, rows, preview=snapshot or code != primary) for code, rows in entries.items()}
            for region, entries in grouped.items()
        },
    }


def overview(db, source, regions, snapshot=False):
    return cached(("regional-overview", source, regions, snapshot), lambda: build_overview(db, source, regions, snapshot))


def series(db, source, regions, codes):
    model, calculator = SOURCES[source]
    def build():
        grouped = grouped_indicators(db, model, regions, codes=codes)
        return {"regions": {
            region: {code: indicator_entry(calculator, rows) for code, rows in entries.items()}
            for region, entries in grouped.items()
        }}
    return cached(("regional-series", source, regions, codes), build)


def build_pdb(db, regions, code, measure, aggregation, method, snapshot=False):
    jenis = "ADHK" if measure == "pertumbuhan" else "ADHB"
    statement = (
        select(Pdb)
        .where(Pdb.kode_wilayah.in_(regions), Pdb.kode == code, Pdb.jenis == jenis)
        .order_by(Pdb.kode_wilayah, Pdb.tahun, Pdb.period)
    )
    if snapshot:
        latest = (
            select(Pdb.kode_wilayah, func.max(Pdb.tahun).label("year"))
            .where(Pdb.kode_wilayah.in_(regions), Pdb.kode == code, Pdb.jenis == jenis, Pdb.nilai.is_not(None))
            .group_by(Pdb.kode_wilayah)
            .subquery()
        )
        statement = statement.join(latest, and_(
            Pdb.kode_wilayah == latest.c.kode_wilayah,
            Pdb.tahun >= latest.c.year - 2,
        ))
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
    if snapshot:
        for region, series in result.items():
            latest_value = next(((period, value) for period, value in reversed(
                list(zip(series["periods"], series["data"]))
            ) if value is not None), None)
            result[region] = (
                {"periods": [latest_value[0]], "data": [latest_value[1]]}
                if latest_value else {"periods": [], "data": []}
            )
    return {"regions": result}


def pdb_series(db, regions, code, measure, aggregation, method, snapshot=False):
    key = ("regional-pdb", regions, code, measure, aggregation, method, snapshot)
    return cached(key, lambda: build_pdb(db, regions, code, measure, aggregation, method, snapshot))
