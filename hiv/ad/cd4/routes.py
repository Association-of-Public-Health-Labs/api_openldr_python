from hiv.ad.cd4.controllers.cd4_summary import (Cd4SummaryIndicators, Cd4SummaryIndicatorsByMonth,
    Cd4PatientsByFacility, Cd4TestedPatientsByFacility, Cd4ValidatedPatientsByFacility)
from hiv.ad.cd4.controllers.cd4_controller_summary import (
    Cd4SummaryRegisteredSamples,
    Cd4SummaryRegisteredSamplesByMonth,
    Cd4SummaryTestedSamples,
    Cd4SummaryTestedSamplesByMonth,
    Cd4SummaryValidatedSamples,
    Cd4SummaryValidatedSamplesByMonth,
    Cd4SummaryRejectedSamples,
    Cd4SummaryRejectedSamplesByMonth,
    Cd4SummaryLowCd4ByProvince,
)
from hiv.ad.cd4.controllers.cd4_controller_facilities import (
    Cd4FacilitiesRegisteredSamples,
    Cd4FacilitiesRegisteredSamplesByMonth,
    Cd4FacilitiesTestedSamples,
    Cd4FacilitiesTestedSamplesByMonth,
    Cd4FacilitiesValidatedSamples,
    Cd4FacilitiesValidatedSamplesByMonth,
    Cd4FacilitiesRejectedSamples,
    Cd4FacilitiesRejectedSamplesByMonth,
    Cd4FacilitiesTestedSamplesByGender,
    Cd4FacilitiesTestedSamplesByAge,
    Cd4FacilitiesTestedSamplesBySpecimenType,
    Cd4FacilitiesTestedSamplesByCd4Range,
    Cd4FacilitiesRejectionReasons,
    Cd4FacilitiesTat,
)
from hiv.ad.cd4.controllers.cd4_controller_laboratory import (
    Cd4LaboratoryRegisteredSamples,
    Cd4LaboratoryRegisteredSamplesByMonth,
    Cd4LaboratoryTestedSamples,
    Cd4LaboratoryTestedSamplesByMonth,
    Cd4LaboratoryValidatedSamples,
    Cd4LaboratoryValidatedSamplesByMonth,
    Cd4LaboratoryRejectedSamples,
    Cd4LaboratoryRejectedSamplesByMonth,
    Cd4LaboratoryTestedSamplesByGender,
    Cd4LaboratoryTestedSamplesByAge,
    Cd4LaboratoryTestedSamplesBySpecimenType,
    Cd4LaboratoryTestedSamplesByCd4Range,
    Cd4LaboratoryRejectionReasons,
    Cd4LaboratoryTat,
)


def cd4_routes(api):
    api.add_resource(Cd4SummaryIndicators, "/hiv/ad/cd4/summary/indicators/")
    api.add_resource(Cd4SummaryIndicatorsByMonth, "/hiv/ad/cd4/summary/indicators_by_month/")
    api.add_resource(Cd4PatientsByFacility, "/hiv/ad/cd4/patients/by_facility/")
    api.add_resource(Cd4TestedPatientsByFacility, "/hiv/ad/cd4/patients/tested_by_facility/")
    api.add_resource(Cd4ValidatedPatientsByFacility, "/hiv/ad/cd4/patients/validated_by_facility/")
    api.add_resource(Cd4FacilitiesRegisteredSamples, "/hiv/ad/cd4/facilities/registered_samples/")
    api.add_resource(Cd4FacilitiesRegisteredSamplesByMonth, "/hiv/ad/cd4/facilities/registered_samples_by_month/")
    api.add_resource(Cd4FacilitiesTestedSamples, "/hiv/ad/cd4/facilities/tested_samples/")
    api.add_resource(Cd4FacilitiesTestedSamplesByMonth, "/hiv/ad/cd4/facilities/tested_samples_by_month/")
    api.add_resource(Cd4FacilitiesValidatedSamples, "/hiv/ad/cd4/facilities/validated_samples/")
    api.add_resource(Cd4FacilitiesValidatedSamplesByMonth, "/hiv/ad/cd4/facilities/validated_samples_by_month/")
    api.add_resource(Cd4FacilitiesRejectedSamples, "/hiv/ad/cd4/facilities/rejected_samples/")
    api.add_resource(Cd4FacilitiesRejectedSamplesByMonth, "/hiv/ad/cd4/facilities/rejected_samples_by_month/")
    api.add_resource(Cd4FacilitiesTestedSamplesByGender, "/hiv/ad/cd4/facilities/tested_samples_by_gender/")
    api.add_resource(Cd4FacilitiesTestedSamplesByAge, "/hiv/ad/cd4/facilities/tested_samples_by_age/")
    api.add_resource(Cd4FacilitiesTestedSamplesBySpecimenType, "/hiv/ad/cd4/facilities/tested_samples_by_specimen_type/")
    api.add_resource(Cd4FacilitiesTestedSamplesByCd4Range, "/hiv/ad/cd4/facilities/tested_samples_by_cd4_range/")
    api.add_resource(Cd4FacilitiesRejectionReasons, "/hiv/ad/cd4/facilities/rejection_reasons/")
    api.add_resource(Cd4FacilitiesTat, "/hiv/ad/cd4/facilities/tat/")
    api.add_resource(Cd4LaboratoryRegisteredSamples, "/hiv/ad/cd4/laboratories/registered_samples/")
    api.add_resource(Cd4LaboratoryRegisteredSamplesByMonth, "/hiv/ad/cd4/laboratories/registered_samples_by_month/")
    api.add_resource(Cd4LaboratoryTestedSamples, "/hiv/ad/cd4/laboratories/tested_samples/")
    api.add_resource(Cd4LaboratoryTestedSamplesByMonth, "/hiv/ad/cd4/laboratories/tested_samples_by_month/")
    api.add_resource(Cd4LaboratoryValidatedSamples, "/hiv/ad/cd4/laboratories/validated_samples/")
    api.add_resource(Cd4LaboratoryValidatedSamplesByMonth, "/hiv/ad/cd4/laboratories/validated_samples_by_month/")
    api.add_resource(Cd4LaboratoryRejectedSamples, "/hiv/ad/cd4/laboratories/rejected_samples/")
    api.add_resource(Cd4LaboratoryRejectedSamplesByMonth, "/hiv/ad/cd4/laboratories/rejected_samples_by_month/")
    api.add_resource(Cd4LaboratoryTestedSamplesByGender, "/hiv/ad/cd4/laboratories/tested_samples_by_gender/")
    api.add_resource(Cd4LaboratoryTestedSamplesByAge, "/hiv/ad/cd4/laboratories/tested_samples_by_age/")
    api.add_resource(Cd4LaboratoryTestedSamplesBySpecimenType, "/hiv/ad/cd4/laboratories/tested_samples_by_specimen_type/")
    api.add_resource(Cd4LaboratoryTestedSamplesByCd4Range, "/hiv/ad/cd4/laboratories/tested_samples_by_cd4_range/")
    api.add_resource(Cd4LaboratoryRejectionReasons, "/hiv/ad/cd4/laboratories/rejection_reasons/")
    api.add_resource(Cd4LaboratoryTat, "/hiv/ad/cd4/laboratories/tat/")
    api.add_resource(Cd4SummaryRegisteredSamples, "/hiv/ad/cd4/summary/registered_samples/")
    api.add_resource(Cd4SummaryRegisteredSamplesByMonth, "/hiv/ad/cd4/summary/registered_samples_by_month/")
    api.add_resource(Cd4SummaryTestedSamples, "/hiv/ad/cd4/summary/tested_samples/")
    api.add_resource(Cd4SummaryTestedSamplesByMonth, "/hiv/ad/cd4/summary/tested_samples_by_month/")
    api.add_resource(Cd4SummaryValidatedSamples, "/hiv/ad/cd4/summary/validated_samples/")
    api.add_resource(Cd4SummaryValidatedSamplesByMonth, "/hiv/ad/cd4/summary/validated_samples_by_month/")
    api.add_resource(Cd4SummaryRejectedSamples, "/hiv/ad/cd4/summary/rejected_samples/")
    api.add_resource(Cd4SummaryRejectedSamplesByMonth, "/hiv/ad/cd4/summary/rejected_samples_by_month/")
    api.add_resource(Cd4SummaryLowCd4ByProvince, "/hiv/ad/cd4/summary/low_cd4_by_province/")
