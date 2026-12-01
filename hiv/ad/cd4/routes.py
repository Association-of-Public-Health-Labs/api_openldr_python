from hiv.ad.cd4.controllers.cd4_summary import Cd4SummaryIndicators, Cd4SummaryIndicatorsByMonth, Cd4PatientsByFacility


def cd4_routes(api):
    api.add_resource(Cd4SummaryIndicators, "/hiv/ad/cd4/summary/indicators/")
    api.add_resource(Cd4SummaryIndicatorsByMonth, "/hiv/ad/cd4/summary/indicators_by_month/")
    api.add_resource(Cd4PatientsByFacility, "/hiv/ad/cd4/patients/by_facility/")
