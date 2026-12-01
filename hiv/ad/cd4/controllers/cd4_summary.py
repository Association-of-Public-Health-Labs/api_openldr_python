"""Protected CD4 controllers following the common API query/response contract."""
from flask import request
from flask_restful import Resource

from hiv.ad.cd4.services.cd4_summary import indicators_by_month_service, indicators_service
from hiv.ad.cd4.services.cd4_patients import patients_by_facility_service
from utilities.controller_helpers import STR_ARG, build_common_parser, run_reporting_endpoint
from utilities.service_helpers import InvalidParameter

_parser = build_common_parser(extra_args=[("age_group", STR_ARG), ("test_date_basis", STR_ARG)])
_patient_parser = build_common_parser(extra_args=[(name, STR_ARG) for name in
    ("age_group", "date_basis", "page", "per_page", "result_type")])


def parse_args(parser=None):
    parser = _parser if parser is None else parser
    # strict=True probes JSON on Flask 3 even for query-only GETs.
    if set(request.args) - {argument.name for argument in parser.args}:
        raise InvalidParameter("Unsupported query parameter")
    for argument in parser.args:
        if argument.action != "append" and len(request.args.getlist(argument.name)) > 1:
            raise InvalidParameter(f"Repeated {argument.name}")
    return parser.parse_args()


class Cd4SummaryIndicators(Resource):
    def get(self):
        """CD4 patients by requesting province, district or health facility.
        ---
        tags: [HIV Advanced Disease/CD4]
        description: >
          Default province list, matching other modules. disaggregation groups
          one level down. health_facility is a name. Registrations use
          RegisteredDateTime; test metrics use AnalysisDateTime (or explicitly
          AuthorisedDateTime). Result source is CD4FinalResult only; latest
          identified person after filters in each independent date population.
          Availability denominator is tested_patients, low denominator is
          result_available_patients. Both boundary days included; max 367 days.
          No dates means the common last-12-month window. No patient data.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
          - $ref: '#/parameters/FacilityType'
          - $ref: '#/parameters/DisaggregationParameter'
          - $ref: '#/parameters/AdAgeGroup'
          - $ref: '#/parameters/AdTestDateBasis'
        responses:
          200:
            description: List of geographic aggregates; empty source returns [].
            schema:
              $ref: '#/definitions/AdCd4Summary'
          400:
            description: Invalid filter or date window.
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
        """Monthly CD4 patients by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4]
        description: >
          Same rules as indicators; independent registration and test month,
          latest person in each month. Empty months zero-filled for geography
          present in either population. Period people cannot be obtained by
          summing months. Default province; no custom data/totals/meta envelope.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
          - $ref: '#/parameters/FacilityType'
          - $ref: '#/parameters/DisaggregationParameter'
          - $ref: '#/parameters/AdAgeGroup'
          - $ref: '#/parameters/AdTestDateBasis'
        responses:
          200:
            description: List of monthly geographic aggregates; no geography invented for empty sources.
            schema:
              $ref: '#/definitions/AdCd4Summary'
          400:
            description: Invalid filter or date window.
          401:
            description: Missing/invalid JWT or missing/inactive account.
          403:
            description: No AD permission; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(parse_args, indicators_by_month_service)


class Cd4PatientsByFacility(Resource):
    def get(self):
        """Paginated CD4 patients for the selected requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4]
        description: >
          Identifiable data: active account, AD and patientData=true under
          Clerk enforcement; Admin in legacy mode. Services denied. Never
          cached; successful access audited without recording patient fields.
          One latest row per EncryptedPatientID in the selected date population,
          then result_type filter. result is CD4FinalResult, no fallback.
          date_basis=registration matches the registration count; use analysis
          or authorised to drill down the corresponding test count. Per-page
          capped at 500. Dates optional (common last 12 months), max 367 days.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
          - $ref: '#/parameters/FacilityType'
          - $ref: '#/parameters/DisaggregationParameter'
          - $ref: '#/parameters/AdAgeGroup'
          - $ref: '#/parameters/AdPatientDateBasis'
          - $ref: '#/parameters/AdResultType'
          - name: page
            in: query
            type: integer
            default: 1
            minimum: 1
          - name: per_page
            in: query
            type: integer
            default: 50
            minimum: 1
            description: Maximum effective size 500.
        responses:
          200:
            description: Standard paginated patient response.
            schema:
              $ref: '#/definitions/AdCd4Patients'
          400:
            description: Invalid filter or date window.
          401:
            description: Missing/invalid JWT or missing/inactive account.
          403:
            description: AD and patient permission required; legacy Admin only.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_patient_parser), patients_by_facility_service)
