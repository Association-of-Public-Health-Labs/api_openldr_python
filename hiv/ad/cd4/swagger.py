"""Swagger 2 contracts for the implemented CD4 aggregates."""
AD_PARAMETERS = {
    "AdProvince": {"name": "province", "in": "query", "type": "array", "items": {"type": "string"},
                   "collectionFormat": "multi", "description": "Exact requesting province name(s), as recorded in AD."},
    "AdDistrict": {"name": "district", "in": "query", "type": "array", "items": {"type": "string"},
                   "collectionFormat": "multi", "description": "Exact requesting district name(s), as recorded in AD."},
    "AdIntervalDates": {"name": "interval_dates", "in": "query", "required": True,
                        "type": "array", "items": {"type": "string", "format": "date"},
                        "collectionFormat": "csv", "minItems": 2, "maxItems": 2,
                        "description": "Two inclusive ISO dates; 1..366 days. Example 2026-10-01,2026-10-31."},
    "AdHealthFacility": {"name": "health_facility", "in": "query", "type": "string",
                         "description": "Exact requesting facility code, not facility name."},
    "AdFacilityType": {"name": "facility_type", "in": "query", "type": "string", "default": "province",
                       "enum": ["province", "district", "health_facility"],
                       "description": "Geographic grouping level when disaggregation=true."},
    "AdDisaggregation": {"name": "disaggregation", "in": "query", "type": "boolean", "default": False},
    "AdAgeGroup": {"name": "age_group", "in": "query", "type": "string", "enum": ["lt15", "ge15"],
                   "description": "AgeInYears. Unknown/negative ages excluded only when an age filter is selected."},
}
_COUNTS = ("registered_patients", "result_available_patients", "low_cd4_patients",
           "missing_result_patients", "unparsed_result_patients", "negative_result_patients",
           "rejected_result_patients", "unknown_age_patients")
_METRIC_PROPERTIES = {name: {"type": "integer", "format": "int64", "minimum": 0} for name in _COUNTS}
_METRIC_PROPERTIES.update({name: {"type": "number", "x-nullable": True, "minimum": 0, "maximum": 100}
                           for name in ("result_available_percent", "low_cd4_percent")})
AD_DEFINITIONS = {
    "AdCd4Metrics": {"type": "object", "properties": _METRIC_PROPERTIES, "required": list(_COUNTS)},
    "AdCd4Row": {"type": "object", "properties": {**_METRIC_PROPERTIES,
        "year": {"type": "integer"}, "month": {"type": "integer", "minimum": 1, "maximum": 12},
        **{name: {"type": "string", "x-nullable": True} for name in ("province", "district", "health_facility")}}},
    "AdCd4Summary": {"type": "object", "required": ["data", "totals", "meta"], "properties": {
        "data": {"type": "array", "items": {"$ref": "#/definitions/AdCd4Row"}},
        "totals": {"$ref": "#/definitions/AdCd4Metrics"},
        "meta": {"type": "object", "description": "Definition ad-cd4-v1, inclusive dates, filters and quality counts."},
    }},
}
