"""One registration list for the application, tests and contract checks.

Import route modules lazily: registration does not initialize database engines
or start external services. New domains must also implement authorization and
their own business tests before joining this list.
"""
from importlib import import_module


API_ROUTE_REGISTRARS = (
    ("dict.routes", "dict_routes"),
    ("auth.routes", "authentication_routes"),
    ("hiv.vl.routes", "vl_routes"),
    ("hiv.eid.routes", "eid_routes"),
    ("hiv.ad.routes", "ad_routes"),
    ("tb.gxpert.routes", "tb_gxpert_routes"),
    ("tb.cultura.routes", "tb_cultura_routes"),
    ("suggestions.routes", "suggestion_routes"),
    ("usage.routes", "usage_routes"),
)


def register_api_routes(api):
    """Register the existing API without changing paths, endpoints or methods."""
    for module_name, registrar_name in API_ROUTE_REGISTRARS:
        getattr(import_module(module_name), registrar_name)(api)
