"""CD4 facilities controllers following the production reporting pipeline."""
from flask_restful import Resource
from utilities.controller_helpers import run_reporting_endpoint
from hiv.ad.cd4.controllers.cd4_args import build_parser, parse_args
from hiv.ad.cd4.services import cd4_services_facilities as services

_parser = build_parser(laboratory=False)


class Cd4FacilitiesRegisteredSamples(Resource):
    def get(self):
        """CD4 registered samples by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on RegisteredDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.registered_samples_service)

class Cd4FacilitiesRegisteredSamplesByMonth(Resource):
    def get(self):
        """CD4 registered samples by month by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on RegisteredDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.registered_samples_by_month_service)

class Cd4FacilitiesTestedSamples(Resource):
    def get(self):
        """CD4 tested samples by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on AnalysisDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.tested_samples_service)

class Cd4FacilitiesTestedSamplesByMonth(Resource):
    def get(self):
        """CD4 tested samples by month by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on AnalysisDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.tested_samples_by_month_service)

class Cd4FacilitiesValidatedSamples(Resource):
    def get(self):
        """CD4 validated samples by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on AuthorisedDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.validated_samples_service)

class Cd4FacilitiesValidatedSamplesByMonth(Resource):
    def get(self):
        """CD4 validated samples by month by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on AuthorisedDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.validated_samples_by_month_service)

class Cd4FacilitiesRejectedSamples(Resource):
    def get(self):
        """CD4 rejected samples by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on RegisteredDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.rejected_samples_service)

class Cd4FacilitiesRejectedSamplesByMonth(Resource):
    def get(self):
        """CD4 rejected samples by month by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on RegisteredDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.rejected_samples_by_month_service)

class Cd4FacilitiesTestedSamplesByGender(Resource):
    def get(self):
        """CD4 tested samples by gender by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on AnalysisDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.tested_samples_by_gender_service)

class Cd4FacilitiesTestedSamplesByAge(Resource):
    def get(self):
        """CD4 tested samples by age by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on AnalysisDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.tested_samples_by_age_service)

class Cd4FacilitiesTestedSamplesBySpecimenType(Resource):
    def get(self):
        """CD4 tested samples by specimen type by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on AnalysisDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.tested_samples_by_specimen_type_service)

class Cd4FacilitiesTestedSamplesByCd4Range(Resource):
    def get(self):
        """CD4 tested samples by cd4 range by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on AnalysisDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.tested_samples_by_cd4_range_service)

class Cd4FacilitiesRejectionReasons(Resource):
    def get(self):
        """CD4 rejection reasons by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on RegisteredDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          One row per location and explicit rejection family (API 5.0).
          rejection_code/rejection_reason are now representative family values;
          source_reasons retains original pairs and counts. Known codes take
          precedence; exact description fallback only for absent codes.
          Blank/NULL pairs are not rejections; empty locations have total 0,
          rejection_group unknown and source_reasons [].
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4RejectionReasons'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.rejection_reasons_service)

class Cd4FacilitiesTat(Resource):
    def get(self):
        """CD4 tat by requesting geography.
        ---
        tags: [HIV Advanced Disease/CD4 Facilities]
        description: >
          Fixed internal window on AuthorisedDateTime; inclusive start/end dates.
          The client never selects the date column. Empty province means all
          source provinces; zero-event source locations are retained for totals
          and monthly series. Each total counts laboratory source rows, like
          VL sample reports, not distinct patients or proven unique specimens.
          Geography uses Requesting fields; province default, province filter drills to districts, district filter drills to facilities.
          CD4FinalResult only; available numeric >=0 without rejection,
          low <200 cells/mm3. No positivity or viral-load suppression inference.
          TAT averages calendar-day boundaries among validated records with
          valid chronological stage pairs; individual fields are never logged.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
        responses:
          200:
            description: Array of laboratory-record aggregates. No patient identifiers.
            schema:
              $ref: '#/definitions/AdCd4SampleReport'
          400:
            description: Invalid or unsupported query parameter.
          401:
            description: Missing/invalid JWT or missing/inactive local account.
          403:
            description: AD permission required; services cannot access AD.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(lambda: parse_args(_parser), services.tat_service)
