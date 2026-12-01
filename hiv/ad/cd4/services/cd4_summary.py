"""CD4 v1: registered laboratory patients, numeric results and <200 cells.

Fixed indicator fields, SQL aggregation, no patient rows returned to Python.
Dates and geography filter BEFORE latest-version selection. Monthly distincts
are independent of whole-period distincts. Clinical EPTS populations are absent.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import re

from sqlalchemy import BigInteger, case, cast, func, literal_column, select

from db.database import db
from hiv.ad.cd4.models.cd4 import cd4_data
from utilities.service_helpers import InvalidParameter

MAX_REPORT_DAYS = 366
METRICS = ("registered_patients", "result_available_patients", "low_cd4_patients",
           "missing_result_patients", "unparsed_result_patients", "negative_result_patients",
           "rejected_result_patients", "unknown_age_patients")
GROUP_COLUMNS = {
    "province": ("province",), "district": ("province", "district"),
    "health_facility": ("province", "district", "health_facility"),
}


@dataclass(frozen=True)
class Cd4Params:
    start: date
    end: date
    provinces: tuple
    districts: tuple
    facility: str | None
    group_by: str
    age_group: str | None


def parse_params(args):
    raw = args.get("interval_dates")
    raw = [raw] if isinstance(raw, str) else raw
    parts = [p.strip() for item in (raw or []) for p in str(item).split(",")]
    if len(parts) != 2 or any(not re.fullmatch(r"\d{4}-\d{2}-\d{2}", p) for p in parts):
        raise InvalidParameter("interval_dates requires two ISO dates")
    try:
        start, end = (date.fromisoformat(p) for p in parts)
    except ValueError:
        raise InvalidParameter("interval_dates contains an invalid date") from None
    if not date(1753, 1, 1) <= start <= end <= date(9999, 12, 30):
        raise InvalidParameter("interval_dates is outside the supported range or inverted")
    if (end - start).days + 1 > MAX_REPORT_DAYS:
        raise InvalidParameter("interval_dates exceeds 366 days")

    def values(name):
        raw = args.get(name)
        raw = raw if isinstance(raw, (list, tuple)) else ([] if raw is None else [raw])
        if any(not isinstance(v, str) or not v.strip() or len(v.strip()) > 80 for v in raw):
            raise InvalidParameter(f"Invalid {name}")
        return tuple(dict.fromkeys(v.strip() for v in raw))

    flag = args.get("disaggregation")
    if flag is not None and str(flag).lower() not in {"true", "false"}:
        raise InvalidParameter("disaggregation must be true or false")
    level = "province" if args.get("facility_type") is None else args["facility_type"]
    if level not in GROUP_COLUMNS:
        raise InvalidParameter("Unknown facility_type")
    age = args.get("age_group")
    if age is not None and age not in {"lt15", "ge15"}:
        raise InvalidParameter("age_group must be lt15 or ge15")
    facility = values("health_facility")
    if len(facility) > 1:
        raise InvalidParameter("health_facility accepts one code")
    return Cd4Params(start, end, values("province"), values("district"),
                     facility[0] if facility else None,
                     level if str(flag).lower() == "true" else "total", age)


def _trim(column):
    return func.nullif(func.ltrim(func.rtrim(column)), "")


def _source(params):
    c = cd4_data.c
    raw = _trim(c.CD4Count)
    filters = [c.RegisteredDateTime >= datetime.combine(params.start, datetime.min.time()),
               c.RegisteredDateTime < datetime.combine(params.end + timedelta(days=1), datetime.min.time())]
    if params.provinces:
        filters.append(c.RequestingProvinceName.in_(params.provinces))
    if params.districts:
        filters.append(c.RequestingDistrictName.in_(params.districts))
    if params.facility:
        filters.append(c.RequestingFacilityCode == params.facility)
    if params.age_group == "lt15":
        filters.extend([c.AgeInYears >= 0, c.AgeInYears < 15])
    elif params.age_group == "ge15":
        filters.append(c.AgeInYears >= 15)
    return select(
        c.id, c.RegisteredDateTime.label("event_date"), c.AgeInYears.label("age"),
        _trim(c.EncryptedPatientID).collate("Latin1_General_100_BIN2").label("patient_key"),
        c.RequestingProvinceName.label("province"), c.RequestingDistrictName.label("district"),
        c.RequestingFacilityCode.label("health_facility"), raw.label("raw_result"),
        func.try_convert(literal_column("decimal(18,4)"), raw).label("numeric_result"),
        case(((_trim(c.LIMSRejectionCode).is_not(None) | _trim(c.LIMSRejectionDesc).is_not(None)), 1),
             else_=0).label("rejected"),
    ).where(*filters).cte("cd4_source")


def _sum(condition, label):
    return func.coalesce(func.sum(cast(case((condition, 1), else_=0), BigInteger)), 0).label(label)


def _aggregate(source, params, execute, *, monthly):
    partition = [source.c.patient_key]
    month = func.datefromparts(func.year(source.c.event_date), func.month(source.c.event_date), 1)
    if monthly:
        partition.append(month)
    ranked = select(source, month.label("month_start"), func.row_number().over(
        partition_by=partition, order_by=(source.c.event_date.desc(), source.c.id.desc())
    ).label("version_rank")).where(source.c.patient_key.is_not(None)).cte("cd4_ranked")
    c = ranked.c
    groups = [c[name] for name in GROUP_COLUMNS.get(params.group_by, ())]
    if monthly:
        groups = [c.month_start, *groups]
    available = (c.rejected == 0) & (c.numeric_result >= 0)
    stmt = select(
        *groups, func.count_big(literal_column("*")).label("registered_patients"),
        _sum(available, "result_available_patients"),
        _sum(available & (c.numeric_result < 200), "low_cd4_patients"),
        _sum(c.raw_result.is_(None), "missing_result_patients"),
        _sum(c.raw_result.is_not(None) & c.numeric_result.is_(None), "unparsed_result_patients"),
        _sum(c.numeric_result < 0, "negative_result_patients"),
        _sum(c.rejected == 1, "rejected_result_patients"),
        _sum(c.age.is_(None) | (c.age < 0), "unknown_age_patients"),
    ).where(c.version_rank == 1)
    if groups:
        stmt = stmt.group_by(*groups).order_by(*groups)
    return [dict(row) for row in execute(stmt).mappings()]


def _metrics(row):
    values = {name: int(row.get(name, 0)) for name in METRICS}

    def percent(numerator, denominator):
        if not denominator:
            return None
        return float((Decimal(numerator) * 100 / Decimal(denominator)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP))

    return {**values, "result_available_percent": percent(values["result_available_patients"], values["registered_patients"]),
            "low_cd4_percent": percent(values["low_cd4_patients"], values["result_available_patients"])}


def _response(params, rows, period_rows, quality, *, monthly):
    total = _metrics({name: sum(int(row[name]) for row in period_rows) for name in METRICS})
    locations = GROUP_COLUMNS.get(params.group_by, ())
    if monthly:
        # Calendar over aggregates only. No individual patient data leaves SQL.
        coordinates = {tuple(row[name] for name in locations) for row in rows}
        coordinates.update(tuple(row[name] for name in locations) for row in period_rows)
        if not locations:
            coordinates = {()}
        lookup = {(row["month_start"], *(row[name] for name in locations)): row for row in rows}
        data, month = [], params.start.replace(day=1)
        while month <= params.end:
            for coordinate in sorted(coordinates, key=lambda v: tuple(str(x or "") for x in v)):
                row = lookup.get((month, *coordinate), {})
                data.append({"year": month.year, "month": month.month,
                             **dict(zip(locations, coordinate)), **_metrics(row)})
            if month.year == params.end.year and month.month == params.end.month:
                break
            month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
    else:
        data = [{**{name: row[name] for name in locations}, **_metrics(row)} for row in rows]
    return {"data": data, "totals": total, "meta": {
        "period_start": params.start.isoformat(), "period_end": params.end.isoformat(),
        "unit": "patients", "geography": "requesting", "group_by": params.group_by,
        "age_group": params.age_group, "definition_version": "ad-cd4-v1",
        "date_basis": "RegisteredDateTime", "result_basis": "CD4Count", "low_cd4_threshold": 200,
        "province": list(params.provinces), "district": list(params.districts), "health_facility": params.facility,
        "quality": {"source_rows": int(quality["source_rows"]),
                    "excluded_missing_patient_key_rows": int(quality["missing_key_rows"]),
                    "discarded_version_rows": int(quality["source_rows"] - quality["missing_key_rows"] - total["registered_patients"])},
    }}


def summary_service(args, *, monthly=False):
    params = parse_params(args)  # before opening the clinical bind
    source = _source(params)
    engine = db.engines["ad"]

    def execute(stmt):
        return db.session.execute(stmt, bind_arguments={"bind": engine})

    # No PK is presumed by the mapping; refuse ambiguous row version selection.
    duplicate = select(source.c.id).group_by(source.c.id).having(func.count_big(literal_column("*")) > 1).limit(1)
    if execute(duplicate).first() is not None:
        raise RuntimeError("Ambiguous CD4 source row identity")
    quality = execute(select(func.count_big(literal_column("*")).label("source_rows"),
                             _sum(source.c.patient_key.is_(None), "missing_key_rows"))).mappings().one()
    period_rows = _aggregate(source, params, execute, monthly=False)
    rows = _aggregate(source, params, execute, monthly=True) if monthly else period_rows
    return _response(params, rows, period_rows, quality, monthly=monthly)


def indicators_service(args):
    return summary_service(args)


def indicators_by_month_service(args):
    return summary_service(args, monthly=True)
