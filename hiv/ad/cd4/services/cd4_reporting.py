"""Small grouped SQL queries for CD4 laboratory-record reports (VL/EID pattern).

No client chooses a date column. Aggregate queries never load patient rows.
A record is a source row, as in VL; it is not a unique specimen or person.
"""
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import BigInteger, Float, case, cast, func, literal_column, select

from hiv.ad.cd4.models.cd4 import cd4_data
from hiv.ad.cd4.services.cd4_common import (
    DATE_COLUMNS, GROUP_COLUMNS, _trim, execute, location_filters, parse_params,
)
from hiv.ad.cd4.services.cd4_rejection_groups import combine_rejection_groups, rejection_group_expression

# Code-owned report policy, deliberately absent from requests.
REPORT_DATES = {"registered": "registration", "tested": "analysis", "validated": "authorised",
                "rejected": "registration", "rejection_reasons": "registration", "tat": "authorised"}


def _text(column):
    return func.coalesce(_trim(column), literal_column("'Unknown'"))


def _sum(condition, name):
    return func.coalesce(func.sum(cast(case((condition, 1), else_=0), BigInteger)), 0).label(name)


def percent(numerator, denominator):
    if not denominator:
        return None
    return float((Decimal(numerator) * 100 / Decimal(denominator)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def geography(params, scope):
    c = cd4_data.c
    if scope == "testing":
        return {"testing_facility_code": _text(c.TestingFacilityCode),
                "testing_facility": _text(c.TestingFacilityName)}
    level = "province" if scope == "province" else params.group_by
    columns = {"province": c.RequestingProvinceName, "district": c.RequestingDistrictName,
               "health_facility": c.RequestingFacilityName}
    return {name: _text(columns[name]) for name in GROUP_COLUMNS[level]}


def coordinates(params, scope):
    groups = geography(params, scope)
    stmt = select(*(col.label(name) for name, col in groups.items())).where(
        *location_filters(params, "testing" if scope == "testing" else "requesting")
    ).distinct()
    return [dict(row) for row in execute(stmt).mappings()]


def _split_column(split, available, number):
    c = cd4_data.c
    if split == "gender":
        return {"sex": _text(func.upper(c.HL7SexCode))}
    if split == "age":
        return {"age_group": case(
            (c.AgeInYears.between(literal_column("0"), literal_column("14")), literal_column("'0-14'")),
            (c.AgeInYears.between(literal_column("15"), literal_column("24")), literal_column("'15-24'")),
            (c.AgeInYears.between(literal_column("25"), literal_column("34")), literal_column("'25-34'")),
            (c.AgeInYears.between(literal_column("35"), literal_column("49")), literal_column("'35-49'")),
            (c.AgeInYears >= literal_column("50"), literal_column("'50+'")), else_=literal_column("'Unknown'"))}
    if split == "specimen_type":
        return {"specimen_type": _text(c.LIMSSpecimenSourceDesc),
                "specimen_code": _text(c.LIMSSpecimenSourceCode),
                "hl7_specimen_code": _text(c.HL7SpecimenSourceCode)}
    if split == "cd4_range":
        return {"cd4_range": case(
            (~available | number.is_(None), literal_column("'Unavailable'")),
            (number < literal_column("100"), literal_column("'0-99'")),
            (number < literal_column("200"), literal_column("'100-199'")),
            (number < literal_column("350"), literal_column("'200-349'")),
            (number < literal_column("500"), literal_column("'350-499'")), else_=literal_column("'500+'"))}
    return {}


def report_service(args, *, kind, scope, monthly=False, split=None):
    params = parse_params(args)
    c = cd4_data.c
    basis = REPORT_DATES[kind]
    event = c[DATE_COLUMNS[basis]]
    geo = geography(params, scope)
    groups = dict(geo)
    raw = _trim(c.CD4FinalResult)
    number = func.try_convert(literal_column("decimal(18,4)"), raw)
    rejected = _trim(c.LIMSRejectionCode).is_not(None) | _trim(c.LIMSRejectionDesc).is_not(None)
    available = ~rejected & (number >= literal_column("0"))
    low = available & (number < literal_column("200"))
    groups.update(_split_column(split, available, number))
    if kind == "rejection_reasons":
        groups.update(rejection_group=rejection_group_expression(c.LIMSRejectionCode, c.LIMSRejectionDesc),
                      rejection_code=_text(c.LIMSRejectionCode), rejection_reason=_text(c.LIMSRejectionDesc))
    if monthly:
        groups = {"year": func.year(event), "month": func.month(event), **groups}
    filters = [event >= datetime.combine(params.start, datetime.min.time()),
               event < datetime.combine(params.end + timedelta(days=1), datetime.min.time()),
               *location_filters(params, "testing" if scope == "testing" else "requesting")]
    if kind == "rejection_reasons":
        filters.append(rejected)
    metrics = [func.count_big(literal_column("*")).label("total")]
    if kind in {"registered", "rejected"}:
        metrics.append(_sum(rejected, "rejected"))
    elif kind not in {"tat", "rejection_reasons"}:
        metrics.extend([
            _sum(raw.is_not(None), "total_not_null"), _sum(raw.is_(None), "total_null"),
            _sum(available, "result_available"), _sum(low, "low_cd4"),
            _sum(available & (number >= literal_column("200")), "not_low_cd4"),
            _sum(rejected, "rejected"),
            _sum(raw.is_not(None) & (number.is_(None) | (number < 0)), "invalid_result"),
        ])
    if kind == "tat":
        for name, start, finish in (
            ("collection_reception", c.SpecimenDatetime, c.ReceivedDateTime),
            ("reception_registration", c.ReceivedDateTime, c.RegisteredDateTime),
            ("registration_analysis", c.RegisteredDateTime, c.AnalysisDateTime),
            ("analysis_validation", c.AnalysisDateTime, c.AuthorisedDateTime),
            ("collection_validation", c.SpecimenDatetime, c.AuthorisedDateTime),
        ):
            valid = start.is_not(None) & finish.is_not(None) & (finish >= start)
            duration = case((valid, cast(func.datediff(literal_column("day"), start, finish), Float)), else_=None)
            metrics.extend([func.avg(duration).label(name), _sum(valid, name + "_count")])
    stmt = select(*(col.label(name) for name, col in groups.items()), *metrics).where(*filters).group_by(*groups.values()).order_by(*groups.values())
    rows = [dict(row) for row in execute(stmt).mappings()]
    if kind == "rejection_reasons":
        rows = combine_rejection_groups(rows, tuple(geo))
    # Keep every source location even without events in the selected period.
    # Only compact aggregate coordinates leave SQL, never source patient rows.
    if not split and kind != "rejection_reasons":
        dims = coordinates(params, scope)
        keys = tuple(groups)
        lookup = {tuple(row[key] for key in keys): row for row in rows}
        periods = [(None, None)]
        if monthly:
            periods, month = [], params.start.replace(day=1)
            while month <= params.end:
                periods.append((month.year, month.month))
                if (month.year, month.month) == (params.end.year, params.end.month):
                    break
                month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
        for year, month in periods:
            for coordinate in dims:
                row = {**({"year": year, "month": month} if monthly else {}), **coordinate}
                lookup.setdefault(tuple(row[key] for key in keys), row)
        rows = [lookup[key] for key in sorted(lookup)]
    else:
        # A location with no events still gets one explicit zero row. Unknown
        # category/reason here is a zero placeholder, never an inferred event.
        geo_keys = tuple(geo)
        present = {tuple(row[key] for key in geo_keys) for row in rows}
        for coordinate in coordinates(params, scope):
            if tuple(coordinate[key] for key in geo_keys) not in present:
                rows.append({**coordinate, **{key: "Unknown" for key in groups if key not in geo}})
    data = []
    for row in rows:
        for metric in metrics:
            row.setdefault(metric.name, None if kind == "tat" and not metric.name.endswith("_count") and metric.name != "total" else 0)
        if kind in {"registered", "rejected"}:
            row["registered"] = int(row["total"])
            row["rejection_percent"] = percent(row["rejected"], row["registered"])
            if kind == "rejected":
                row["total"] = row["rejected"]
        elif kind not in {"tat", "rejection_reasons"}:
            row[kind] = int(row["total"])
            row["low_cd4_percent"] = percent(row["low_cd4"], row["result_available"])
            row["result_available_percent"] = percent(row["result_available"], row["total"])
        if scope != "testing":
            row["requesting_facility"] = row["health_facility"] if "health_facility" in row else row["district"] if "district" in row else row["province"]
        row.update(start_date=params.start.isoformat(), end_date=params.end.isoformat())
        if kind == "rejection_reasons":
            row.setdefault("source_reasons", [])
            if row["total"] == 0:
                row["rejection_group"] = "unknown"
        data.append(row)
    return data
