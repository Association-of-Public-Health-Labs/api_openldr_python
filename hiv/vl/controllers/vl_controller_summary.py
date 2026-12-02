
from hiv.vl.services.vl_services_summary import (
    summary_tested_samples_by_specimen_type_service,
    summary_tested_samples_by_equipment_service,
)
from flask_restful import Resource

from hiv.vl.services.vl_services_summary import (
    header_indicators_service_by_month,
    number_of_samples_service_by_month,
    viral_suppression_service_by_month,
    tat_service_by_month,
    suppression_by_province_service_by_month,
    samples_history_service_by_month,
    tat_vs_disalinks_service,
)
from utilities.controller_helpers import (
    VL_FILTER_ARGS,
    build_common_parser,
    run_reporting_endpoint,
)


# Shared parser for all VL summary endpoints.
_parser = build_common_parser(extra_args=VL_FILTER_ARGS)


class VlSummaryHeaderIndicatorsByMonth(Resource):
    def get(self):
        """
        Retrieve header indicator counts for the summary dashboard
        ---
        tags:
            - HIV Viral Load/Summary
        parameters:
            - $ref: '#/parameters/IntervalDates'
            - $ref: '#/parameters/ProvinceParameter'
            - $ref: '#/parameters/DistrictParameter'
            - $ref: '#/parameters/HealthFacilityParameter'
            - $ref: '#/parameters/FacilityType'
            - $ref: '#/parameters/DisaggregationParameter'
        responses:
            200:
                description: Header indicator counts (registered, tested, suppressed, not_suppressed, rejected)
            401:
                description: Missing or invalid JWT token
            500:
                description: An Error Occurred
        """
        return run_reporting_endpoint(
            _parser.parse_args, header_indicators_service_by_month
        )


class VlSummaryNumberOfSamplesByMonth(Resource):
    def get(self):
        """
        Retrieve monthly sample counts for the summary dashboard
        ---
        tags:
            - HIV Viral Load/Summary
        parameters:
            - $ref: '#/parameters/IntervalDates'
            - $ref: '#/parameters/ProvinceParameter'
            - $ref: '#/parameters/DistrictParameter'
            - $ref: '#/parameters/HealthFacilityParameter'
            - $ref: '#/parameters/FacilityType'
            - $ref: '#/parameters/DisaggregationParameter'
        responses:
            200:
                description: Monthly sample counts grouped by year/month
            401:
                description: Missing or invalid JWT token
            500:
                description: An Error Occurred
        """
        return run_reporting_endpoint(
            _parser.parse_args, number_of_samples_service_by_month
        )


class VlSummaryViralSuppressionByMonth(Resource):
    def get(self):
        """
        Retrieve monthly viral suppression trend for the summary dashboard
        ---
        tags:
            - HIV Viral Load/Summary
        parameters:
            - $ref: '#/parameters/IntervalDates'
            - $ref: '#/parameters/ProvinceParameter'
            - $ref: '#/parameters/DistrictParameter'
            - $ref: '#/parameters/HealthFacilityParameter'
            - $ref: '#/parameters/FacilityType'
            - $ref: '#/parameters/DisaggregationParameter'
        responses:
            200:
                description: Monthly suppression trend (suppressed, not_suppressed)
            401:
                description: Missing or invalid JWT token
            500:
                description: An Error Occurred
        """
        return run_reporting_endpoint(
            _parser.parse_args, viral_suppression_service_by_month
        )


class VlSummaryTatByMonth(Resource):
    def get(self):
        """
        Retrieve monthly turnaround time summary for the dashboard
        ---
        tags:
            - HIV Viral Load/Summary
        description: >
            Rows with a result and a non-negative collection-to-reception
            interval. ✱ No 90-day cap: the legacy API meant to apply one but
            never did.
        parameters:
            - $ref: '#/parameters/IntervalDates'
            - $ref: '#/parameters/ProvinceParameter'
            - $ref: '#/parameters/DistrictParameter'
            - $ref: '#/parameters/HealthFacilityParameter'
            - $ref: '#/parameters/FacilityType'
            - $ref: '#/parameters/DisaggregationParameter'
        responses:
            200:
                description: Monthly TAT averages (collection_reception, reception_registration, registration_analysis, analysis_validation)
            401:
                description: Missing or invalid JWT token
            500:
                description: An Error Occurred
        """
        return run_reporting_endpoint(_parser.parse_args, tat_service_by_month)


class VlSummarySuppressionByProvinceByMonth(Resource):
    def get(self):
        """
        Retrieve viral suppression counts grouped by province (provincial map)
        ---
        tags:
            - HIV Viral Load/Summary
        parameters:
            - $ref: '#/parameters/IntervalDates'
            - $ref: '#/parameters/ProvinceParameter'
            - $ref: '#/parameters/DistrictParameter'
            - $ref: '#/parameters/HealthFacilityParameter'
            - $ref: '#/parameters/FacilityType'
            - $ref: '#/parameters/DisaggregationParameter'
        responses:
            200:
                description: "Suppression counts per RequestingProvinceName; with disaggregation=true and facility_type=province&province=<P>, per RequestingDistrictName of that province (province and location hold the district)"
            401:
                description: Missing or invalid JWT token
            500:
                description: An Error Occurred
        """
        return run_reporting_endpoint(
            _parser.parse_args, suppression_by_province_service_by_month
        )


class VlSummarySamplesHistoryByMonth(Resource):
    def get(self):
        """
        Retrieve historical sample counts by year/month
        ---
        tags:
            - HIV Viral Load/Summary
        parameters:
            - $ref: '#/parameters/IntervalDates'
            - $ref: '#/parameters/ProvinceParameter'
            - $ref: '#/parameters/DistrictParameter'
            - $ref: '#/parameters/HealthFacilityParameter'
            - $ref: '#/parameters/FacilityType'
            - $ref: '#/parameters/DisaggregationParameter'
        responses:
            200:
                description: "Monthly indicators by registration month (registered, tested, suppressed, rejected, non_validated)"
            401:
                description: Missing or invalid JWT token
            500:
                description: An Error Occurred
        """
        return run_reporting_endpoint(
            _parser.parse_args, samples_history_service_by_month
        )


class VlSummaryTatVsDisalinks(Resource):
    def get(self):
        """
        Retrieve national TAT vs number of Disa*Link sites per semester
        ---
        tags:
            - HIV Viral Load/Summary
        description: >
            Static series copied from the legacy API (last semester 20S1).
            Takes no filters.
        responses:
            200:
                description: List of {semester, disalinks, tat}
            401:
                description: Missing or invalid JWT token
            500:
                description: An Error Occurred
        """
        return run_reporting_endpoint(_parser.parse_args, tat_vs_disalinks_service)


class VlSummaryTestedSamplesBySpecimenType(Resource):
    def get(self):
        """Analysed VL tests by specimen type.
        ---
        tags: [HIV Viral Load/Summary]
        description: >
          Counts source rows with AnalysisDateTime in the inclusive date interval,
          independent of result availability. Date selection and mappings are
          internal. Grouping: national totals by group.
          No conventional-laboratory default exclusion. Blank/padded codes are
          normalized; unknown, other and inconsistent specimen groups remain
          visible so group totals conserve the analysed population. SAT is
          classified using its LIMS description. No patient identifiers.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
          - $ref: '#/parameters/LabCodeParameter'
          - $ref: '#/parameters/AgeRangeParameter'
        responses:
          200:
            description: Array of aggregate counts; no data returns [].
            schema:
              $ref: '#/definitions/VlTestsBySpecimenType'
          400:
            description: Invalid request filters.
          401:
            description: Missing/invalid token or missing/inactive account.
          403:
            description: No VL permission; legacy health-facility reports require Admin.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(_parser.parse_args, summary_tested_samples_by_specimen_type_service)


class VlSummaryTestedSamplesByEquipment(Resource):
    def get(self):
        """Analysed VL tests by equipment.
        ---
        tags: [HIV Viral Load/Summary]
        description: >
          Counts source rows with AnalysisDateTime in the inclusive date interval,
          independent of result availability. Date selection and mappings are
          internal. Grouping: national totals by group.
          No conventional-laboratory default exclusion. Blank/padded codes are
          normalized; unknown, other and inconsistent specimen groups remain
          visible so group totals conserve the analysed population. SAT is
          classified using its LIMS description. No patient identifiers.
        parameters:
          - $ref: '#/parameters/IntervalDates'
          - $ref: '#/parameters/ProvinceParameter'
          - $ref: '#/parameters/DistrictParameter'
          - $ref: '#/parameters/HealthFacilityParameter'
          - $ref: '#/parameters/LabCodeParameter'
          - $ref: '#/parameters/AgeRangeParameter'
        responses:
          200:
            description: Array of aggregate counts; no data returns [].
            schema:
              $ref: '#/definitions/VlTestsByEquipment'
          400:
            description: Invalid request filters.
          401:
            description: Missing/invalid token or missing/inactive account.
          403:
            description: No VL permission; legacy health-facility reports require Admin.
          500:
            description: An error occurred.
        """
        return run_reporting_endpoint(_parser.parse_args, summary_tested_samples_by_equipment_service)
