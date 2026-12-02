"""Common CD4 request parser: only dates, location, and lab identity."""
from flask import request
from utilities.controller_helpers import LIST_ARG, STR_ARG, build_common_parser
from utilities.service_helpers import InvalidParameter


def build_parser(*, laboratory=False, patients=False):
    extra = [("lab_code", LIST_ARG)] if laboratory else []
    if patients:
        extra.extend((name, STR_ARG) for name in ("page", "per_page", "result_type"))
    parser = build_common_parser(extra_args=extra)
    # Geographic drill-down follows selected province/district automatically.
    parser.remove_argument("facility_type")
    parser.remove_argument("disaggregation")
    return parser


def parse_args(parser):
    allowed = {argument.name for argument in parser.args}
    if set(request.args) - allowed:
        raise InvalidParameter("Unsupported query parameter")
    for argument in parser.args:
        if argument.action != "append" and len(request.args.getlist(argument.name)) > 1:
            raise InvalidParameter(f"Repeated {argument.name}")
    return parser.parse_args()
