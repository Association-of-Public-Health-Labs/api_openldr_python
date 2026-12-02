"""CD4 summary reports; each service owns its date column."""
from hiv.ad.cd4.services.cd4_reporting import report_service


def registered_samples_service(args):
    return report_service(args, kind="registered", scope="province", monthly=False, split=None)

def registered_samples_by_month_service(args):
    return report_service(args, kind="registered", scope="province", monthly=True, split=None)

def tested_samples_service(args):
    return report_service(args, kind="tested", scope="province", monthly=False, split=None)

def tested_samples_by_month_service(args):
    return report_service(args, kind="tested", scope="province", monthly=True, split=None)

def validated_samples_service(args):
    return report_service(args, kind="validated", scope="province", monthly=False, split=None)

def validated_samples_by_month_service(args):
    return report_service(args, kind="validated", scope="province", monthly=True, split=None)

def rejected_samples_service(args):
    return report_service(args, kind="rejected", scope="province", monthly=False, split=None)

def rejected_samples_by_month_service(args):
    return report_service(args, kind="rejected", scope="province", monthly=True, split=None)

def low_cd4_by_province_service(args):
    return report_service(args, kind="tested", scope="province", monthly=False, split=None)
