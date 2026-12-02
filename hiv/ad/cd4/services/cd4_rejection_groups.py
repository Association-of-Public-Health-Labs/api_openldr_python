"""Explicit CD4 rejection families, based on the approved codes and source profile.

Only static dictionary values become SQL literals (SQL Server GROUP BY/pyodbc).
Unknown codes are retained in source_reasons; no fuzzy inference is applied.
"""
from sqlalchemy import case, func, literal_column

MAPPING_VERSION = "cd4-rejections-v1"
# Stable key: representative code, display label, source code aliases, descriptions.
REJECTION_GROUPS = {
    "expired_specimen": ("48HRS", "Amostra fora do prazo", ("48HRS", "OLD48", "DAY3", "OLD30", "AM30D", "15DIA"),
        ("Sample Older than 48 hrs", "CD4 sample older than 48 hours", "Specimen 3 days old on receipt",
         "Specimens older than 30 min", "Amostra entregue >30 dias colh", "Amostra com mais de 15 dias")),
    "missing_specimen": ("NSRP", "Amostra ausente ou recipiente vazio", ("NSRP", "RSA", "EMPT"),
        ("No Specimen Received", "Requisicao sem Amostra", "Empty container received")),
    "clotted_specimen": ("COA", "Amostra coagulada", ("COA", "CLOT"),
        ("Amostra Coagulada", "Clotted anti coagulated sample")),
    "technical_failure": ("MACH", "Falha de equipamento ou erro t\u00e9cnico", ("MACH", "ERRTC"),
        ("Machine Breakdown", "Error tecnico")),
    "laboratory_accident": ("ACC", "Acidente de laborat\u00f3rio", ("ACC",), ("Laboratory Accident",)),
    "repeat_collection": ("REPIT", "Repetir colheita", ("REPIT", "SPUN2", "REJOL"),
        ("Repeat Collection", "please repeat", "Repeat sample collection")),
    "reagent_shortage": ("FDR", "Falta de reagentes", ("FDR", "OS"),
        ("Falts de reagente", "Not done. Reagent out of stock")),
    "duplicate_registration": ("DUPRG", "Registo duplicado", ("DUPRG",), ("Double registration",)),
    "insufficient_specimen": ("INS", "Amostra insuficiente", ("INS",), ("Insufficient Sample",)),
    "haemolysed_specimen": ("HAEM", "Amostra hemolisada", ("HAEM",), ("Haemolysed Samples",)),
    "inadequate_label": ("INLS", "Rotulagem inadequada", ("INLS",), ("Inadequately labeled samples",)),
    "unlabelled_specimen": ("AMONR", "Amostra sem r\u00f3tulo", ("AMONR", "SPUN"),
        ("Specimen Not Labelled", "Specimen unlabelled")),
    "wrong_container": ("ERR", "Tubo ou recipiente incorrecto", ("ERR", "INCT"),
        ("Blood received in wrong tube", "Incorrect Container/Tube")),
    "name_mismatch": ("NAME", "Nomes n\u00e3o correspondentes", ("NAME",), ("Names not corresponding",)),
    "contaminated_specimen": ("CONU", "Amostra contaminada", ("CONU", "AMCON"),
        ("Spec contaminated with urine", "Amostra contaminada com Produt")),
    "dry_specimen": ("DRY", "Amostra seca", ("DRY",), ("Dry Specimen",)),
    "missing_clinical_details": ("NOCD", "Sem informa\u00e7\u00e3o cl\u00ednica", ("NOCD",), ("No Clinical Details",)),
    "other": ("OUTR", "Outros motivos", ("OUTR",), ("OUTR",)),
}


def _literal(value):
    return literal_column("N'" + value.replace("'", "''") + "'")


def rejection_group_expression(code_column, description_column):
    code = func.upper(func.coalesce(func.ltrim(func.rtrim(code_column)), _literal("")))
    description = func.upper(func.coalesce(func.ltrim(func.rtrim(description_column)), _literal(""))).collate("Latin1_General_100_CI_AI")
    # An explicit known code wins, even when its description differs. Original
    # pairs remain visible for reconciliation. Description fallback: absent code only.
    return case(
        *[(code.in_(tuple(_literal(alias) for alias in values[2])), _literal(group))
          for group, values in REJECTION_GROUPS.items()],
        *[((code == _literal("")) & description.in_(tuple(_literal(alias.upper()) for alias in values[3])), _literal(group))
          for group, values in REJECTION_GROUPS.items()],
        else_=_literal("other"))


def combine_rejection_groups(rows, geo_keys):
    """Merge compact SQL pair counts, never individual laboratory/patient rows."""
    grouped = {}
    for row in rows:
        group = row["rejection_group"]
        key = tuple(row[name] for name in geo_keys) + (group,)
        if key not in grouped:
            code, label, *_ = REJECTION_GROUPS[group]
            grouped[key] = {**{name: row[name] for name in geo_keys},
                            "rejection_group": group, "rejection_code": code,
                            "rejection_reason": label, "total": 0, "source_reasons": []}
        item = grouped[key]
        item["total"] += int(row["total"])
        item["source_reasons"].append({"rejection_code": row["rejection_code"],
                                       "rejection_reason": row["rejection_reason"],
                                       "total": int(row["total"])})
    return [grouped[key] for key in sorted(grouped)]
