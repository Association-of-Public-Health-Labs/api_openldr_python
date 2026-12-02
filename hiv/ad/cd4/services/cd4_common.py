"""Minimal shared requests; date columns are selected by services, never clients."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
import re

from sqlalchemy import func, literal_column

from db.database import db
from hiv.ad.cd4.models.cd4 import cd4_data
from utilities.service_helpers import InvalidParameter, coerce_interval_dates

# Twelve calendar months plus both inclusive boundary days can span 367 days.
MAX_REPORT_DAYS = 367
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
    lab_codes: tuple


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
        parts = [part.strip() for value in raw for part in str(value).split(",") if part.strip()]
        if any(len(part) > 80 for part in parts):
            raise InvalidParameter(f"Invalid {name}")
        return tuple(dict.fromkeys(parts))

    provinces, districts = values("province"), values("district")
    facility = args.get("health_facility")
    if facility is not None:
        if not isinstance(facility, str) or len(facility.strip()) > 80:
            raise InvalidParameter("Invalid health_facility name")
        facility = facility.strip() or None
    # Same geographic hierarchy as VL/EID, inferred from the selected location.
    level = "health_facility" if districts or facility else "district" if provinces else "province"
    return Cd4Params(start, end, provinces, districts, facility, level, values("lab_code"))


def _trim(column):
    return func.nullif(func.ltrim(func.rtrim(column)), literal_column("''"))


def location_filters(params, scope="requesting"):
    c = cd4_data.c
    province, district, facility = (
        (c.testingProvinceName, c.TestingDistrictName, c.TestingFacilityName)
        if scope == "testing" else
        (c.RequestingProvinceName, c.RequestingDistrictName, c.RequestingFacilityName)
    )
    filters = []
    if params.provinces:
        filters.append(_trim(province).in_(params.provinces))
    if params.districts:
        filters.append(_trim(district).in_(params.districts))
    if params.facility:
        filters.append(_trim(facility) == params.facility)
    if params.lab_codes:
        filters.append(c.TestingFacilityCode.in_(params.lab_codes))
    return filters


def source_filters(params, date_basis):
    c = cd4_data.c
    event = c[DATE_COLUMNS[date_basis]]
    filters = [event >= datetime.combine(params.start, datetime.min.time()),
               event < datetime.combine(params.end + timedelta(days=1), datetime.min.time())]
    return [*filters, *location_filters(params)]


def execute(stmt):
    return db.session.execute(stmt, bind_arguments={"bind": db.engines["ad"]})
