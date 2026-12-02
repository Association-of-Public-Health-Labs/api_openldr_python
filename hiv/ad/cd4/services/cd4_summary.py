"""Distinct-person CD4 summary retained separately from sample record reports."""
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy import BigInteger, case, cast, func, literal_column, select
from hiv.ad.cd4.models.cd4 import cd4_data
from hiv.ad.cd4.services.cd4_common import (
    GROUP_COLUMNS, DATE_COLUMNS, _trim, execute, parse_params, source_filters,
)
from hiv.ad.cd4.services.cd4_reporting import coordinates, _text
METRICS = ("registered_patients", "tested_patients", "result_available_patients", "low_cd4_patients",
           "missing_result_patients", "unparsed_result_patients", "negative_result_patients",
           "rejected_result_patients", "unknown_age_patients")

def _source(params, date_basis):
    c = cd4_data.c
    raw = _trim(c.CD4FinalResult)
    return select(
        c.id, c[DATE_COLUMNS[date_basis]].label("event_date"), c.AgeInYears.label("age"),
        _trim(c.EncryptedPatientID).collate("Latin1_General_100_BIN2").label("patient_key"),
        _text(c.RequestingProvinceName).label("province"), _text(c.RequestingDistrictName).label("district"),
        _text(c.RequestingFacilityName).label("health_facility"), raw.label("raw_result"),
        func.try_convert(literal_column("decimal(18,4)"), raw).label("numeric_result"),
        case(((_trim(c.LIMSRejectionCode).is_not(None) | _trim(c.LIMSRejectionDesc).is_not(None)), 1),
             else_=0).label("rejected"),
    ).where(*source_filters(params, date_basis)).cte("cd4_source")


def assert_unique_ids(source):
    duplicate = select(source.c.id).group_by(source.c.id).having(func.count_big(literal_column("*")) > 1).limit(1)
    if execute(duplicate).first() is not None:
        raise RuntimeError("Ambiguous CD4 source row identity")


def _sum(condition, label):
    return func.coalesce(func.sum(cast(case((condition, 1), else_=0), BigInteger)), 0).label(label)


def _aggregate(source, params, *, monthly, registration):
    partition = [source.c.patient_key]
    month = func.datefromparts(func.year(source.c.event_date), func.month(source.c.event_date), 1)
    if monthly:
        partition.append(month)
    ranked = select(source, month.label("month_start"), func.row_number().over(
        partition_by=partition, order_by=(source.c.event_date.desc(), source.c.id.desc())
    ).label("version_rank")).where(source.c.patient_key.is_not(None)).cte("cd4_ranked")
    c = ranked.c
    groups = [c[name] for name in GROUP_COLUMNS[params.group_by]]
    if monthly:
        groups = [c.month_start, *groups]
    available = (c.rejected == 0) & (c.numeric_result >= 0)
    metrics = [func.count_big(literal_column("*")).label("registered_patients")] if registration else [
        func.count_big(literal_column("*")).label("tested_patients"),
        _sum(available, "result_available_patients"),
        _sum(available & (c.numeric_result < 200), "low_cd4_patients"),
        _sum(c.raw_result.is_(None), "missing_result_patients"),
        _sum(c.raw_result.is_not(None) & c.numeric_result.is_(None), "unparsed_result_patients"),
        _sum(c.numeric_result < 0, "negative_result_patients"),
        _sum(c.rejected == 1, "rejected_result_patients"),
        _sum(c.age.is_(None) | (c.age < 0), "unknown_age_patients"),
    ]
    stmt = select(*groups, *metrics).where(c.version_rank == 1).group_by(*groups).order_by(*groups)
    return [dict(row) for row in execute(stmt).mappings()]


def _metrics(row):
    values = {name: int(row.get(name, 0)) for name in METRICS}

    def percent(numerator, denominator):
        if not denominator:
            return None
        return float((Decimal(numerator) * 100 / Decimal(denominator)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP))

    return {**values, "result_available_percent": percent(values["result_available_patients"], values["tested_patients"]),
            "low_cd4_percent": percent(values["low_cd4_patients"], values["result_available_patients"])}


def summary_service(args, *, monthly=False):
    params = parse_params(args)
    locations = GROUP_COLUMNS[params.group_by]
    keys = (("month_start",) if monthly else ()) + locations
    lookup = {}
    for registration, basis in ((True, "registration"), (False, "analysis")):
        source = _source(params, basis)
        assert_unique_ids(source)
        for row in _aggregate(source, params, monthly=monthly, registration=registration):
            key = tuple(row[name] for name in keys)
            lookup.setdefault(key, {}).update(row)
    geography_rows = coordinates(params, "requesting")
    if monthly:
        all_coordinates = {tuple(row[name] for name in locations) for row in geography_rows}
        all_coordinates.update(key[1:] for key in lookup)
        month = params.start.replace(day=1)
        while month <= params.end:
            for coordinate in all_coordinates:
                lookup.setdefault((month, *coordinate), dict(zip(keys, (month, *coordinate))))
            if month.year == params.end.year and month.month == params.end.month:
                break
            month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
    else:
        for row in geography_rows:
            lookup.setdefault(tuple(row[name] for name in locations), row)
    data = []
    for key in sorted(lookup, key=lambda v: tuple(str(x or "") for x in v)):
        row = lookup[key]
        data.append({"requesting_facility": row[params.group_by],
                     **{name: row[name] for name in locations},
                     **({"year": row["month_start"].year, "month": row["month_start"].month} if monthly else {}),
                     **_metrics(row), "start_date": params.start.isoformat(), "end_date": params.end.isoformat()})
    return data


def indicators_service(args):
    return summary_service(args)


def indicators_by_month_service(args):
    return summary_service(args, monthly=True)
