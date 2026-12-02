"""VL analysed source-record counts by specimen or equipment, one grouped query."""
from sqlalchemy import func, literal_column
from hiv.vl.models.vl import VlData
from hiv.vl.services.vl_common import (
    age_range_filters, date_between_inclusive, lab_code_filters, parse_vl_params,
    requesting_group_column, split_values,
)
from hiv.vl.services.vl_dimension_groups import (
    EQUIPMENT_LABELS, SPECIMEN_LABELS, equipment_group_expression, specimen_group_expression,
)
from utilities.service_helpers import InvalidParameter


def grouped_test_counts_service(req_args, *, scope, dimension):
    params = parse_vl_params(req_args)
    if params.facility_type not in {"province", "district", "health_facility"}:
        raise InvalidParameter("Unknown facility_type")
    if dimension == "specimen":
        group, key, display, labels = specimen_group_expression(), "specimen_group", "specimen_type", SPECIMEN_LABELS
    elif dimension == "equipment":
        group, key, display, labels = equipment_group_expression(), "equipment_group", "equipment", EQUIPMENT_LABELS
    else:
        raise ValueError("Unsupported internal VL dimension")
    if scope == "laboratory":
        locations = {"testing_facility": VlData.TestingFacilityName}
        geo = {"province": VlData.TestingProvinceName, "district": VlData.TestingDistrictName,
               "health_facility": VlData.TestingFacilityName}
    elif scope in {"summary", "facility"}:
        locations = {"requesting_facility": requesting_group_column(params)} if scope == "facility" else {}
        geo = {"province": VlData.RequestingProvinceName, "district": VlData.RequestingDistrictName,
               "health_facility": VlData.RequestingFacilityName}
    else:
        raise ValueError("Unsupported internal VL scope")
    # The service owns the test date. Use the project's whole-day helper;
    # no registration/validation selector and no implicit conventional-lab exclusion.
    filters = [date_between_inclusive(VlData.AnalysisDateTime, params.dates),
               *lab_code_filters(params, conventional_default=False), *age_range_filters(params)]
    for name,column in geo.items():
        values = split_values(req_args.get(name))
        if values:
            filters.append(column.in_(values))
    columns = [column.label(name) for name,column in locations.items()]
    groups = [*locations.values(), group]
    rows = (VlData.query.with_entities(*columns, group.label(key), func.count_big(literal_column("*")).label("total"))
            .filter(*filters).group_by(*groups).order_by(*groups).all())
    # Only aggregate rows leave SQL. No patient identifiers/clinical rows are selected.
    data = []
    for row in rows:
        values = row._asdict()
        values[display] = labels[values[key]]
        values.update(total=int(values["total"]), start_date=params.dates[0], end_date=params.dates[1])
        data.append(values)
    return data
