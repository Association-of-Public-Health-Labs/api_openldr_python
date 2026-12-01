"""CD4-specific schemas; common geography and date parameters are reused."""
AD_PARAMETERS = {
    "AdAgeGroup": {"name": "age_group", "in": "query", "type": "string", "enum": ["lt15", "ge15"],
                   "description": "AgeInYears. Unknown/negative ages excluded only with this filter."},
    "AdTestDateBasis": {"name": "test_date_basis", "in": "query", "type": "string",
                        "enum": ["analysis", "authorised"], "default": "analysis",
                        "description": "Test window on AnalysisDateTime or AuthorisedDateTime. Registrations always use RegisteredDateTime. No date fallback."},
    "AdPatientDateBasis": {"name": "date_basis", "in": "query", "type": "string",
                           "enum": ["registration", "analysis", "authorised"], "default": "registration",
                           "description": "Patient date window matching the selected registration/test indicator."},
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
