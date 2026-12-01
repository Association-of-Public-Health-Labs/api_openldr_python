"""Aggregate CD4 Resources using the API's common authentication/error pipeline."""
from flask import request
from flask_restful import Resource

from hiv.ad.cd4.services.cd4_summary import indicators_by_month_service, indicators_service
from utilities.controller_helpers import STR_ARG, build_common_parser, run_reporting_endpoint
from utilities.service_helpers import InvalidParameter

_parser = build_common_parser(extra_args=[("age_group", STR_ARG)])


def parse_args():
    # reqparse strict=True probes its default JSON source on Flask 3 and raises
    # 415 for ordinary GETs. Validate query names explicitly, then parse args only.
    if set(request.args) - {argument.name for argument in _parser.args}:
        raise InvalidParameter("Unsupported query parameter")
    for name in ("health_facility", "facility_type", "disaggregation", "age_group"):
        if len(request.args.getlist(name)) > 1:
            raise InvalidParameter(f"Repeated {name}")
    return _parser.parse_args()


class Cd4SummaryIndicators(Resource):
    def get(self):
        """Registered CD4 patients and numeric results for one period.
        ---
        tags: [HIV Advanced Disease/CD4]
        description: >
          CD4 v1 uses RegisteredDateTime, EncryptedPatientID and CD4Count.
          Latest row per person after filters. Available means numeric >=0
          without rejection; low means <200. Counts laboratory registrations,
          not an EPTS screening-order population. Dates include both days.
        parameters:
          - $ref: '#/parameters/AdIntervalDates'
          - $ref: '#/parameters/AdProvince'
          - $ref: '#/parameters/AdDistrict'
          - $ref: '#/parameters/AdHealthFacility'
          - $ref: '#/parameters/AdFacilityType'
          - $ref: '#/parameters/AdDisaggregation'
          - $ref: '#/parameters/AdAgeGroup'
        responses:
          200:
            description: Aggregate data, period totals and definition/quality metadata. Zero denominator gives null percent.
            schema:
              $ref: '#/definitions/AdCd4Summary'
          400:
            description: Invalid, unsupported or repeated filter; interval must be 1 to 366 days.
          401:
            description: Missing/invalid JWT or missing/inactive account.
          403:
            description: No AD permission; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(parse_args, indicators_service)


class Cd4SummaryIndicatorsByMonth(Resource):
    def get(self):
        """Monthly registered CD4 patients and numeric results.
        ---
        tags: [HIV Advanced Disease/CD4]
        description: >
          Same CD4 v1 rules, latest row per person in each month. Empty months
          are filled with zero; whole-period totals recalculate distinct people
          and must not be obtained by adding monthly counts. First/last months
          include only the requested days. No patient identifiers are returned.
        parameters:
          - $ref: '#/parameters/AdIntervalDates'
          - $ref: '#/parameters/AdProvince'
          - $ref: '#/parameters/AdDistrict'
          - $ref: '#/parameters/AdHealthFacility'
          - $ref: '#/parameters/AdFacilityType'
          - $ref: '#/parameters/AdDisaggregation'
          - $ref: '#/parameters/AdAgeGroup'
        responses:
          200:
            description: Monthly aggregate data, recalculated period totals and metadata.
            schema:
              $ref: '#/definitions/AdCd4Summary'
          400:
            description: Invalid, unsupported or repeated filter; interval must be 1 to 366 days.
          401:
            description: Missing/invalid JWT or missing/inactive account.
          403:
            description: No AD permission; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(parse_args, indicators_by_month_service)
