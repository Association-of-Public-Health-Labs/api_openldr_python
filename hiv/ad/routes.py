"""Register only implemented AD modules."""
from hiv.ad.cd4.routes import cd4_routes


def ad_routes(api):
    cd4_routes(api)
