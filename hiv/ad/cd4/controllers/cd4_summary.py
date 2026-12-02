"""Protected CD4 controllers following the common API query/response contract."""
from flask_restful import Resource
from hiv.ad.cd4.controllers.cd4_args import build_parser, parse_args as parse_cd4_args
from hiv.ad.cd4.services.cd4_summary import indicators_by_month_service, indicators_service
from hiv.ad.cd4.services.cd4_patients import (
    patients_by_facility_service, tested_patients_by_facility_service, validated_patients_by_facility_service,
)
from utilities.controller_helpers import run_reporting_endpoint

_parser = build_parser()
_patient_parser = build_parser(patients=True)


def parse_args(parser=None):
    return parse_cd4_args(_parser if parser is None else parser)


class Cd4SummaryIndicators(Resource):
    def get(self):
        """CD4 patients by requesting province, district or health facility.
        ---
        tags: [HIV Advanced Disease/CD4]
        description: >
          Default province list, matching other modules. Province/district
          filters drill to the next level. Blank locations mean no filter. health_facility is a name. Registrations use
          RegisteredDateTime; test metrics use AnalysisDateTime. Result source is CD4FinalResult only; latest
          identified person after filters in each independent date population.
          Availability denominator is tested_patients, low denominator is
          result_available_patients. Both boundary days included; max 367 days.
          No dates means the common last-12-month window. No patient data.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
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
          Fixed RegisteredDateTime window; use tested_by_facility or
          validated_by_facility for analysis/validation populations. Per-page
          capped at 500. Dates optional (common last 12 months), max 367 days.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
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


class Cd4TestedPatientsByFacility(Resource):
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
          Fixed AnalysisDateTime window; use tested_by_facility or
          validated_by_facility for analysis/validation populations. Per-page
          capped at 500. Dates optional (common last 12 months), max 367 days.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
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
        return run_reporting_endpoint(lambda: parse_args(_patient_parser), tested_patients_by_facility_service)


class Cd4ValidatedPatientsByFacility(Resource):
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
          Fixed AuthorisedDateTime window; use tested_by_facility or
          validated_by_facility for analysis/validation populations. Per-page
          capped at 500. Dates optional (common last 12 months), max 367 days.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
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
        return run_reporting_endpoint(lambda: parse_args(_patient_parser), validated_patients_by_facility_service)
