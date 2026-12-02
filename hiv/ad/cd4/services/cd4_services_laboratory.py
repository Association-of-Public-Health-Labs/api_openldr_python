"""CD4 laboratory reports; each service owns its date column."""
from hiv.ad.cd4.services.cd4_reporting import report_service


def registered_samples_service(args):
    return report_service(args, kind="registered", scope="testing", monthly=False, split=None)

def registered_samples_by_month_service(args):
    return report_service(args, kind="registered", scope="testing", monthly=True, split=None)

def tested_samples_service(args):
    return report_service(args, kind="tested", scope="testing", monthly=False, split=None)

def tested_samples_by_month_service(args):
    return report_service(args, kind="tested", scope="testing", monthly=True, split=None)

def validated_samples_service(args):
    return report_service(args, kind="validated", scope="testing", monthly=False, split=None)

def validated_samples_by_month_service(args):
    return report_service(args, kind="validated", scope="testing", monthly=True, split=None)

def rejected_samples_service(args):
    return report_service(args, kind="rejected", scope="testing", monthly=False, split=None)

def rejected_samples_by_month_service(args):
    return report_service(args, kind="rejected", scope="testing", monthly=True, split=None)

def tested_samples_by_gender_service(args):
    return report_service(args, kind="tested", scope="testing", monthly=False, split='gender')

def tested_samples_by_age_service(args):
    return report_service(args, kind="tested", scope="testing", monthly=False, split='age')

def tested_samples_by_specimen_type_service(args):
    return report_service(args, kind="tested", scope="testing", monthly=False, split='specimen_type')

def tested_samples_by_cd4_range_service(args):
    return report_service(args, kind="tested", scope="testing", monthly=False, split='cd4_range')

def rejection_reasons_service(args):
    return report_service(args, kind="rejection_reasons", scope="testing", monthly=False, split=None)

def tat_service(args):
    return report_service(args, kind="tat", scope="testing", monthly=False, split=None)
