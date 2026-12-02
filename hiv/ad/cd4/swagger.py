"""CD4-specific schemas; common geography and date parameters are reused."""
from hiv.ad.cd4.services.cd4_rejection_groups import REJECTION_GROUPS

AD_PARAMETERS = {
    "AdResultType": {"name": "result_type", "in": "query", "type": "string",
                     "enum": ["available", "low", "missing", "unparsed", "negative", "rejected"],
                     "description": "CD4FinalResult class, applied after latest person selection. Low: numeric >=0 and <200, without rejection."},
}
_COUNTS = ("registered_patients", "tested_patients", "result_available_patients", "low_cd4_patients",
           "missing_result_patients", "unparsed_result_patients", "negative_result_patients",
           "rejected_result_patients", "unknown_age_patients")
_METRICS = {name: {"type": "integer", "format": "int64", "minimum": 0} for name in _COUNTS}
_METRICS.update({name: {"type": "number", "x-nullable": True, "minimum": 0, "maximum": 100}
                 for name in ("result_available_percent", "low_cd4_percent")})
_PATIENT = {name: {"type": "string", "x-nullable": True} for name in (
    "request_id", "name", "first_name", "last_name", "sex", "requesting_province", "requesting_district",
    "requesting_facility", "requesting_facility_code", "testing_facility", "result", "cd4_count",
    "cd4_percentage", "poc_cd4_count", "poc_cd4_percentage", "cd3_count", "cd3_percentage", "remarks",
    "poc_remarks", "rejection_code", "rejection_reason")}
_PATIENT.update({name: {"type": "integer", "x-nullable": True} for name in ("age_in_years", "age_in_days")})
_PATIENT.update({name: {"type": "string", "format": "date-time", "x-nullable": True} for name in (
    "date_of_birth", "specimen_date", "received_date", "registered_date", "analysis_date", "authorised_date")})
AD_DEFINITIONS = {
    "AdCd4Row": {"type": "object", "properties": {**_METRICS,
        "year": {"type": "integer"}, "month": {"type": "integer", "minimum": 1, "maximum": 12},
        **{name: {"type": "string", "x-nullable": True} for name in
           ("requesting_facility", "province", "district", "health_facility")},
        "start_date": {"type": "string", "format": "date"}, "end_date": {"type": "string", "format": "date"}}},
    "AdCd4Summary": {"type": "array", "items": {"$ref": "#/definitions/AdCd4Row"}},
    "AdCd4Patient": {"type": "object", "properties": _PATIENT},
    "AdCd4Patients": {"type": "object", "required": ["status", "page", "per_page", "total_count", "total_pages", "data"],
        "properties": {"status": {"type": "string", "enum": ["success"]},
                       **{name: {"type": "integer"} for name in ("page", "per_page", "total_count", "total_pages")},
                       "data": {"type": "array", "items": {"$ref": "#/definitions/AdCd4Patient"}}}},
}

# Source-record reports are independent of the distinct-person summaries.
_SAMPLE_COUNTS = ("total", "registered", "tested", "validated", "rejected", "total_not_null", "total_null",
                  "result_available", "low_cd4", "not_low_cd4", "invalid_result")
_SAMPLE_FIELDS = {name: {"type": "integer", "format": "int64", "minimum": 0} for name in _SAMPLE_COUNTS}
_SAMPLE_FIELDS.update({name: {"type": "number", "x-nullable": True} for name in (
    "low_cd4_percent", "result_available_percent", "rejection_percent", "collection_reception",
    "reception_registration", "registration_analysis", "analysis_validation", "collection_validation")})
_SAMPLE_FIELDS.update({name: {"type": "integer", "minimum": 0} for name in (
    "year", "month", "collection_reception_count", "reception_registration_count", "registration_analysis_count",
    "analysis_validation_count", "collection_validation_count")})
_SAMPLE_FIELDS.update({name: {"type": "string"} for name in (
    "province", "district", "health_facility", "requesting_facility", "testing_facility", "testing_facility_code",
    "sex", "age_group", "specimen_type", "specimen_code", "hl7_specimen_code", "cd4_range", "rejection_code", "rejection_reason")})
_SAMPLE_FIELDS.update({name: {"type": "string", "format": "date"} for name in ("start_date", "end_date")})
AD_DEFINITIONS["AdCd4SampleReport"] = {"type": "array", "items": {"type": "object", "properties": _SAMPLE_FIELDS},
    "description": "Source-row sample reports, not distinct patients. Fixed service-owned dates. CD4 in cells/mm3; low <200 is an operational threshold, not a complete clinical diagnosis. Map joins by province/district labels; no coordinates invented."}

_REJECTION_PAIR = {"type": "object", "required": ["rejection_code", "rejection_reason", "total"], "properties": {
    "rejection_code": {"type": "string", "description": "Trimmed source code; Unknown when absent."},
    "rejection_reason": {"type": "string", "description": "Trimmed source description; Unknown when absent."},
    "total": {"type": "integer", "format": "int64", "minimum": 1}}}
AD_DEFINITIONS["AdCd4RejectionReasons"] = {
    "type": "array", "description": "API 5.0: one row per location and rejection family, not per original pair. Fixed RegisteredDateTime window. Blank/NULL pairs are not rejections. Zero-event locations have unknown group, total 0 and empty source_reasons.",
    "items": {"type": "object", "required": ["rejection_group", "rejection_code", "rejection_reason", "total", "source_reasons", "start_date", "end_date"], "properties": {
        **{name: _SAMPLE_FIELDS[name] for name in ("province", "district", "health_facility", "requesting_facility", "testing_facility", "testing_facility_code", "total", "start_date", "end_date")},
        "rejection_group": {"type": "string", "enum": [*REJECTION_GROUPS, "unknown"], "description": "Stable family key. Other includes unmapped codes; no fuzzy matching."},
        "rejection_code": {"type": "string", "description": "Representative family code, not the original source code. Unknown for a zero row."},
        "rejection_reason": {"type": "string", "description": "Family display label; source descriptions are in source_reasons."},
        "source_reasons": {"type": "array", "items": _REJECTION_PAIR, "description": "Original trimmed code/description pairs and counts; their sum equals total. Known code takes precedence; exact accent-insensitive description fallback only when code is absent."}}}}
