"""Code-owned VL specimen/equipment groups; SQL Server 2014 compatible.

All SQL literals below come from these static maps, never request/source text.
The source may contain padded codes. SAT needs its specimen description.
"""
from sqlalchemy import case, func, literal_column
from hiv.vl.models.vl import VlData

MAPPING_VERSION = "vl-test-dimensions-v1"
SPECIMEN_LABELS = {
    "plasma": "Plasma", "dried_blood_spot": "Sangue seco em papel de filtro",
    "whole_blood": "Sangue total", "ambiguous": "Amb\u00edguo/inconsistente",
    "other": "Outros tipos de amostra", "unknown": "N\u00e3o informado",
}
EQUIPMENT_GROUPS = {
    "cobas_6800": ("C680A", "C6800"),
    "alinity": ("ALNTY", "ALNTA", "ALNTB", "ALINK"),
    "panther": ("PNTHA", "PNTHC", "PNTHR"),
    "m2000": ("M2000", "M200A", "M200B"),
    "mpima_pima": ("MPIMA", "PIMA"),
    "genexpert": ("GENEX", "GENED"),
}
EQUIPMENT_LABELS = {
    "cobas_6800": "cobas 6800", "alinity": "Alinity", "panther": "Panther",
    "m2000": "m2000", "mpima_pima": "m-PIMA/PIMA", "genexpert": "GeneXpert",
    "other": "Outros equipamentos", "unknown": "N\u00e3o informado",
}
SPECIMEN_DESCRIPTIONS = {
    "plasma": ("PLASMA", "PLASMA SECO"),
    "dried_blood_spot": ("SANGUE SECO EM PAPEL DE FILTRO", "MANCHA DE SANGUE SECO"),
    "whole_blood": ("SANGUE TOTAL", "SANGUE"),
}


def _sql_text(value):
    """Static map values only. Literal GROUP BY prevents pyodbc error 8120."""
    return literal_column("N'" + value.replace("'", "''") + "'")


def _normal(column):
    return func.upper(func.coalesce(func.ltrim(func.rtrim(column)), _sql_text("")))


def specimen_group_expression():
    code = _normal(VlData.LIMSSpecimenSourceCode)
    description = _normal(VlData.LIMSSpecimenSourceDesc).collate("Latin1_General_100_CI_AI")
    desc_group = case(*[(description.in_(tuple(_sql_text(v) for v in aliases)), _sql_text(group))
                        for group, aliases in SPECIMEN_DESCRIPTIONS.items()], else_=_sql_text(""))
    code_group = case(
        (code.in_((_sql_text("PL"), _sql_text("PSC"))), _sql_text("plasma")),
        (code == _sql_text("DBS"), _sql_text("dried_blood_spot")),
        (code == _sql_text("SA"), _sql_text("whole_blood")), else_=_sql_text(""))
    return case(
        ((code == _sql_text("")) & (description == _sql_text("")), _sql_text("unknown")),
        ((code == _sql_text("SAT")) & desc_group.in_((_sql_text("plasma"), _sql_text("whole_blood"))), desc_group),
        (code == _sql_text("SAT"), _sql_text("ambiguous")),
        ((code_group != _sql_text("")) & ((description == _sql_text("")) | (code_group == desc_group)), code_group),
        (code_group != _sql_text(""), _sql_text("ambiguous")),
        ((code == _sql_text("")) & (desc_group != _sql_text("")), desc_group),
        else_=_sql_text("other"))


def equipment_group_expression():
    code = _normal(VlData.LIMSAnalyzerCode)
    return case(
        (code == _sql_text(""), _sql_text("unknown")),
        *[(code.in_(tuple(_sql_text(v) for v in aliases)), _sql_text(group))
          for group, aliases in EQUIPMENT_GROUPS.items()], else_=_sql_text("other"))
