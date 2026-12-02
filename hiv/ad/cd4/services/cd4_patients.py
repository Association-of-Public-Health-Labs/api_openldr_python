"""Identifiable CD4 drill-down, protected by the common patient capability."""
from datetime import date, datetime
from math import ceil

from sqlalchemy import func, literal_column, select

from hiv.ad.cd4.models.cd4 import cd4_data
from hiv.ad.cd4.services.cd4_summary import (
    _source, assert_unique_ids, execute, parse_params, source_filters,
)
from utilities.auth_helpers import require_admin
from utilities.service_helpers import InvalidParameter

# Full source schema is mapped; the patient response selects clinical fields only.
PATIENT_FIELDS = {
    "request_id": "RequestID", "first_name": "FIRSTNAME", "last_name": "SURNAME",
    "sex": "HL7SexCode", "age_in_years": "AgeInYears", "age_in_days": "AgeInDays",
    "date_of_birth": "DOB", "requesting_province": "RequestingProvinceName",
    "requesting_district": "RequestingDistrictName", "requesting_facility": "RequestingFacilityName",
    "requesting_facility_code": "RequestingFacilityCode", "testing_facility": "TestingFacilityName",
    "specimen_date": "SpecimenDatetime", "received_date": "ReceivedDateTime",
    "registered_date": "RegisteredDateTime", "analysis_date": "AnalysisDateTime",
    "authorised_date": "AuthorisedDateTime", "result": "CD4FinalResult",
    "cd4_count": "CD4Count", "cd4_percentage": "CD4Percentage", "poc_cd4_count": "PoCCD4Count",
    "poc_cd4_percentage": "PoCCD4Percentage", "cd3_count": "CD3Count",
    "cd3_percentage": "CD3Percentage", "remarks": "Remarks", "poc_remarks": "PoCRemarks",
    "rejection_code": "LIMSRejectionCode", "rejection_reason": "LIMSRejectionDesc",
}


def _patients(args, basis):
    _, denied = require_admin(args)
    if denied:
        return denied
    params = parse_params(args)
    try:
        page = int(args.get("page") or 1)
        per_page = min(int(args.get("per_page") or 50), 500)
    except (TypeError, ValueError):
        raise InvalidParameter("page and per_page must be whole numbers") from None
    if page < 1 or per_page < 1:
        raise InvalidParameter("page and per_page must be at least 1")
    result_type = args.get("result_type")
    if result_type not in {None, "available", "low", "missing", "unparsed", "negative", "rejected"}:
        raise InvalidParameter("Invalid result_type")
    c = cd4_data.c
    # Reuse the aggregate population and version selection before result filtering.
    source = _source(params, basis)
    assert_unique_ids(source)
    ranked = select(source, func.row_number().over(
        partition_by=source.c.patient_key,
        order_by=(source.c.event_date.desc(), source.c.id.desc())).label("version_rank")
    ).where(source.c.patient_key.is_not(None)).cte("cd4_patient_ranked")
    r = ranked.c
    available = (r.rejected == 0) & (r.numeric_result >= 0)
    filters = [r.version_rank == 1]
    if result_type:
        filters.append({"available": available, "low": available & (r.numeric_result < 200),
                        "missing": r.raw_result.is_(None),
                        "unparsed": r.raw_result.is_not(None) & r.numeric_result.is_(None),
                        "negative": r.numeric_result < 0, "rejected": r.rejected == 1}[result_type])
    # IDs have already been checked for uniqueness in exactly this selected source.
    query = select(*(c[column].label(name) for name, column in PATIENT_FIELDS.items()),
                   func.nullif(func.ltrim(func.rtrim(func.concat(
                       func.coalesce(c.FIRSTNAME, ""), " ", func.coalesce(c.SURNAME, "")))), "").label("name")
    ).select_from(ranked.join(cd4_data, r.id == c.id)).where(*filters, *source_filters(params, basis))
    total = int(execute(select(func.count_big(literal_column("*"))).select_from(query.subquery())).scalar_one())
    rows = execute(query.order_by(r.event_date.desc(), r.id.desc()).offset((page - 1) * per_page).limit(per_page)).mappings()
    data = [{name: value.isoformat() if isinstance(value, (datetime, date)) else value
             for name, value in row.items()} for row in rows]
    return {"status": "success", "page": page, "per_page": per_page, "total_count": total,
            "total_pages": ceil(total / per_page), "data": data}


# Fixed temporal populations: no client date-basis selector.
def patients_by_facility_service(args):
    return _patients(args, "registration")


def tested_patients_by_facility_service(args):
    return _patients(args, "analysis")


def validated_patients_by_facility_service(args):
    return _patients(args, "authorised")
