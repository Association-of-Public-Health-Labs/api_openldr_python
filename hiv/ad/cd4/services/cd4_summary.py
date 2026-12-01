"""CD4 SQL aggregates using independent registration and testing windows."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import re

from sqlalchemy import BigInteger, case, cast, func, literal_column, select

from db.database import db
from hiv.ad.cd4.models.cd4 import cd4_data
from utilities.service_helpers import InvalidParameter, coerce_interval_dates

# Twelve calendar months plus both inclusive boundary days can span 367 days.
MAX_REPORT_DAYS = 367
METRICS = ("registered_patients", "tested_patients", "result_available_patients", "low_cd4_patients",
           "missing_result_patients", "unparsed_result_patients", "negative_result_patients",
           "rejected_result_patients", "unknown_age_patients")
GROUP_COLUMNS = {
    "province": ("province",), "district": ("province", "district"),
    "health_facility": ("province", "district", "health_facility"),
}
DATE_COLUMNS = {"registration": "RegisteredDateTime", "analysis": "AnalysisDateTime",
                "authorised": "AuthorisedDateTime"}


@dataclass(frozen=True)
class Cd4Params:
    start: date
    end: date
    provinces: tuple
    districts: tuple
    facility: str | None
    group_by: str
    age_group: str | None
    test_date_basis: str


def parse_params(args):
    raw = args.get("interval_dates")
    if raw is None:
        raw = coerce_interval_dates(None)
    raw = [raw] if isinstance(raw, str) else raw
    parts = [p.strip() for item in raw for p in str(item).split(",")]
    if len(parts) != 2 or any(not re.fullmatch(r"\d{4}-\d{2}-\d{2}", p) for p in parts):
        raise InvalidParameter("interval_dates requires two ISO dates")
    try:
        start, end = (date.fromisoformat(p) for p in parts)
    except ValueError:
        raise InvalidParameter("interval_dates contains an invalid date") from None
    if not date(1753, 1, 1) <= start <= end <= date(9999, 12, 30):
        raise InvalidParameter("interval_dates is outside the supported range or inverted")
    if (end - start).days + 1 > MAX_REPORT_DAYS:
        raise InvalidParameter("interval_dates exceeds 367 days")

    def values(name):
        raw = args.get(name)
        raw = raw if isinstance(raw, (list, tuple)) else ([] if raw is None else [raw])
        parts = [part.strip() for value in raw for part in str(value).split(",")]
        if any(not part or len(part) > 80 for part in parts):
            raise InvalidParameter(f"Invalid {name}")
        return tuple(dict.fromkeys(parts))

    flag = str(args.get("disaggregation") or "false").lower()
    if flag not in {"true", "false", "1", "0", "yes", "no"}:
        raise InvalidParameter("Invalid disaggregation")
    level = "province" if args.get("facility_type") is None else args["facility_type"]
    if level not in GROUP_COLUMNS:
        raise InvalidParameter("Unknown facility_type")
    if flag in {"true", "1", "yes"}:
        level = {"province": "district", "district": "health_facility", "health_facility": "health_facility"}[level]
    age = args.get("age_group")
    if age is not None and age not in {"lt15", "ge15"}:
        raise InvalidParameter("age_group must be lt15 or ge15")
    facility = args.get("health_facility")
    if facility is not None:
        if not isinstance(facility, str) or not facility.strip() or len(facility.strip()) > 80:
            raise InvalidParameter("Invalid health_facility name")
        facility = facility.strip()
    basis = args.get("test_date_basis") or "analysis"
    if basis not in {"analysis", "authorised"}:
        raise InvalidParameter("test_date_basis must be analysis or authorised")
    return Cd4Params(start, end, values("province"), values("district"), facility, level, age, basis)


def _trim(column):
    return func.nullif(func.ltrim(func.rtrim(column)), "")


def source_filters(params, date_basis):
    c = cd4_data.c
    event = c[DATE_COLUMNS[date_basis]]
    filters = [event >= datetime.combine(params.start, datetime.min.time()),
               event < datetime.combine(params.end + timedelta(days=1), datetime.min.time())]
    if params.provinces:
        filters.append(c.RequestingProvinceName.in_(params.provinces))
    if params.districts:
        filters.append(c.RequestingDistrictName.in_(params.districts))
    if params.facility:
        filters.append(c.RequestingFacilityName == params.facility)
    if params.age_group == "lt15":
        filters.extend([c.AgeInYears >= 0, c.AgeInYears < 15])
    elif params.age_group == "ge15":
        filters.append(c.AgeInYears >= 15)
    return filters


def _source(params, date_basis):
    c = cd4_data.c
    raw = _trim(c.CD4FinalResult)
    return select(
        c.id, c[DATE_COLUMNS[date_basis]].label("event_date"), c.AgeInYears.label("age"),
        _trim(c.EncryptedPatientID).collate("Latin1_General_100_BIN2").label("patient_key"),
        c.RequestingProvinceName.label("province"), c.RequestingDistrictName.label("district"),
        c.RequestingFacilityName.label("health_facility"), raw.label("raw_result"),
        func.try_convert(literal_column("decimal(18,4)"), raw).label("numeric_result"),
        case(((_trim(c.LIMSRejectionCode).is_not(None) | _trim(c.LIMSRejectionDesc).is_not(None)), 1),
             else_=0).label("rejected"),
    ).where(*source_filters(params, date_basis)).cte("cd4_source")


def execute(stmt):
    return db.session.execute(stmt, bind_arguments={"bind": db.engines["ad"]})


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
    for registration, basis in ((True, "registration"), (False, params.test_date_basis)):
        source = _source(params, basis)
        assert_unique_ids(source)
        for row in _aggregate(source, params, monthly=monthly, registration=registration):
            key = tuple(row[name] for name in keys)
            lookup.setdefault(key, {}).update(row)
    if monthly:
        coordinates = {key[1:] for key in lookup}
        month = params.start.replace(day=1)
        while month <= params.end:
            for coordinate in coordinates:
                lookup.setdefault((month, *coordinate), dict(zip(keys, (month, *coordinate))))
            if month.year == params.end.year and month.month == params.end.month:
                break
            month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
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
