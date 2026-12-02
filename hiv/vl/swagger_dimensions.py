"""Swagger schemas for the additive VL specimen/equipment test reports."""
from hiv.vl.services.vl_dimension_groups import EQUIPMENT_LABELS, SPECIMEN_LABELS

_COMMON = {
    "total": {"type": "integer", "format": "int64", "minimum": 0},
    "start_date": {"type": "string", "format": "date"}, "end_date": {"type": "string", "format": "date"},
    "requesting_facility": {"type": "string", "x-nullable": True},
    "testing_facility": {"type": "string", "x-nullable": True},
}
VL_DIMENSION_DEFINITIONS = {
    "VlTestsBySpecimenType": {"type": "array", "items": {"type": "object", "properties": {
        **_COMMON, "specimen_group": {"type": "string", "enum": list(SPECIMEN_LABELS)},
        "specimen_type": {"type": "string"}}, "required": ["specimen_group", "specimen_type", "total", "start_date", "end_date"]}},
    "VlTestsByEquipment": {"type": "array", "items": {"type": "object", "properties": {
        **_COMMON, "equipment_group": {"type": "string", "enum": list(EQUIPMENT_LABELS)},
        "equipment": {"type": "string"}}, "required": ["equipment_group", "equipment", "total", "start_date", "end_date"]}},
}
