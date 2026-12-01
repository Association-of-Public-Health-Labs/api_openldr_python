"""Execute the actual AD SQL on the explicit, empty SQL Server test target.

Only database guards are rewritten. The production query body is unchanged;
configuration contains synthetic codes, not presumed production code mappings.
No connection to DB_HIV_AD and no SQLite substitute for T-SQL validation.
"""
from pathlib import Path
import re

import pytest

from tests.test_user_deactivation_migration import _batches, sqlserver_sandbox
from tools.sqlserver_test_target import DATABASE_PATTERN

SQL = Path(__file__).resolve().parents[1] / "sql/ad"


def sandbox_script(name, database):
    if not DATABASE_PATTERN.fullmatch(database):
        raise ValueError("Explicit disposable database required")
    script = (SQL / name).read_text(encoding="utf-8")
    assert script.count("USE [HivAdvancedDisease];") == 1
    assert script.count("DB_NAME() <> N'HivAdvancedDisease'") == 1
    return script.replace("USE [HivAdvancedDisease];", f"USE [{database}];").replace(
        "DB_NAME() <> N'HivAdvancedDisease'", f"DB_NAME() <> N'{database}'")


@pytest.fixture
def ad_sql(sqlserver_sandbox):
    sql = sqlserver_sandbox
    # Exact types/lengths from the supplied DDL for the columns used by queries.
    # Unused clinical/PII columns are deliberately absent from this projection.
    for table in ("CD4", "TBLam", "Cryptococcus"):
        is_cd4 = table == "CD4"
        length = 80 if is_cd4 else 50
        result_columns = {
            "CD4": "CD4Count varchar(80), PoCCD4Count varchar(80), CD4FinalResult varchar(80)",
            "TBLam": "TBLAMResult varchar(80)",
            "Cryptococcus": "CryptoFinalResult varchar(80)",
        }[table]
        sql.execute(f"""CREATE TABLE dbo.[{table}] (
            id int IDENTITY(1,1) NOT NULL,
            RequestID varchar(26) {'NOT NULL' if table == 'TBLam' else 'NULL'},
            EncryptedPatientID varchar({80 if is_cd4 else 64}) NULL,
            UNIQUEID varchar(31) NULL,
            RegisteredDateTime datetime NULL, SpecimenDatetime datetime NULL,
            AuthorisedDateTime datetime NULL, AgeInYears int NULL,
            RequestingProvinceName varchar({length}) NULL,
            RequestingDistrictName varchar({length}) NULL,
            RequestingFacilityCode varchar({80 if is_cd4 else 15}) NULL,
            LIMSRejectionCode varchar({80 if is_cd4 else 10}) NULL,
            LIMSRejectionDesc varchar({80 if is_cd4 else 250}) NULL,
            HL7SpecimenSourceCode varchar(10) NULL,
            LIMSSpecimenSourceCode varchar(10) NULL, {result_columns}
        );""")
    return sql


def add(sql, table, patient, value, date="2026-10-10", *, age=30, specimen=None,
        rejected=False, province="Maputo", unique=None):
    column = {"CD4": "CD4Count", "TBLam": "TBLAMResult", "Cryptococcus": "CryptoFinalResult"}[table]
    sql.execute(f"""INSERT INTO dbo.[{table}]
        (RequestID, EncryptedPatientID, UNIQUEID, {column}, RegisteredDateTime,
         SpecimenDatetime, AuthorisedDateTime, AgeInYears, RequestingProvinceName,
         RequestingDistrictName, RequestingFacilityCode, HL7SpecimenSourceCode,
         LIMSSpecimenSourceCode, LIMSRejectionCode)
        VALUES ('synthetic-request', ?, ?, ?, ?, ?, ?, ?, ?, 'District', 'US1', ?, ?, ?);""",
        (patient, unique, value, date, date, date, age, province,
         specimen, specimen, "R" if rejected else None))


def query(sql, *, changes=None, mappings=True):
    script = sandbox_script("01_laboratory_indicators.sql", sql.database)
    settings = {
        "PeriodStart": "'20261001'", "PeriodEndExclusive": "'20261101'",
        "PatientKeyColumn": "'EncryptedPatientID'", "DateColumn": "'RegisteredDateTime'",
        "CD4Column": "'CD4Count'", "AcceptCandidateRules": "1",
    }
    settings.update(changes or {})
    for name, literal in settings.items():
        script, count = re.subn(rf"(DECLARE @{name} [\w(),]+ = )[^;]+;", rf"\g<1>{literal};", script)
        assert count == 1, name
    if mappings:
        script = script.replace("-- END CONFIGURATION", """
INSERT INTO @ResultMap VALUES
 ('TBLAM', N'POS', 'POSITIVE'), ('TBLAM', N'NEG', 'NEGATIVE'),
 ('CRAG', N'POS', 'POSITIVE'), ('CRAG', N'NEG', 'NEGATIVE');
INSERT INTO @SpecimenMap VALUES ('S', 'S', 'SERUM'), ('C', 'C', 'CSF');
-- END CONFIGURATION""")
    return run(sql, script)


def run(sql, script):
    sets = []
    for batch in _batches(script):
        cursor = sql.execute(batch)
        while True:
            if cursor.description:
                fields = [c[0] for c in cursor.description]
                sets.append([dict(zip(fields, row)) for row in cursor.fetchall()])
            if not cursor.nextset():
                break
        cursor.close()
    return sets


def totals(sets, scope="PERIOD"):
    return [r for r in sets[-1] if r["scope_kind"] == scope and r["is_total"] == 1]


def test_ad_sql_versions_boundaries_cascades_privacy_and_reapplication(ad_sql):
    sql = ad_sql
    add(sql, "CD4", "synthetic-a", "120", "2026-10-01")
    for patient, value, options in (
        ("synthetic-a", "150", {}), ("synthetic-b", "200", {}),
        ("synthetic-c", "<200", {}), ("synthetic-d", None, {}),
        ("synthetic-young", "50", {"age": 14}),
        ("synthetic-reject", "100", {"rejected": True}),
        ("synthetic-negative", "-1", {}),
        ("synthetic-unknown-age", "100", {"age": None}),
        (None, "25", {}), ("synthetic-out", "20", {"date": "2026-11-01"}),
        ("synthetic-no-date", "20", {"date": None}),
    ):
        add(sql, "CD4", patient, value, **options)
    add(sql, "TBLam", "synthetic-a", "NEG", "2026-10-01")
    add(sql, "TBLam", "synthetic-a", "POS")
    add(sql, "TBLam", "synthetic-young", "NEG", age=14)
    add(sql, "TBLam", "synthetic-b", "POS")
    add(sql, "TBLam", "synthetic-unknown-age", "reactive?", age=None)
    add(sql, "TBLam", "synthetic-unlinked", "POS")
    add(sql, "Cryptococcus", "synthetic-a", "NEG", "2026-10-01", specimen="S")
    add(sql, "Cryptococcus", "synthetic-a", "POS", specimen="S")
    add(sql, "Cryptococcus", "synthetic-a", "NEG", specimen="C")
    add(sql, "Cryptococcus", "synthetic-a", "POS", specimen="UNKNOWN")
    add(sql, "Cryptococcus", "synthetic-young", "NEG", age=14, specimen="S")
    add(sql, "Cryptococcus", "synthetic-unknown-age", "POS", age=None, specimen="S", rejected=True)
    before = {t: sql.scalar(f"SELECT COUNT_BIG(*) FROM dbo.[{t}]") for t in ("CD4", "TBLam", "Cryptococcus")}
    sets = query(sql)
    total = totals(sets)[0]
    assert [total[k] for k in ("cd4_patients", "cd4_numeric_result_patients", "cd4_low_numeric_patients",
            "low_cd4_with_lam_result", "low_cd4_lam_positive", "low_cd4_with_serum_result",
            "low_cd4_serum_positive", "serum_positive_with_csf_result")] == [8, 4, 3, 2, 1, 2, 1, 1]
    assert float(total["pct_cd4_numeric"]) == 50
    assert float(total["pct_cd4_low"]) == 75
    assert float(total["pct_lam_coverage_candidate"]) == 66.67
    assert float(total["pct_lam_positive"]) == 50
    assert float(total["pct_csf_candidate"]) == 100
    assert "synthetic-a" not in repr(sets)
    assert {r["geography_level"] for r in sets[-1]} == {"TOTAL", "PROVINCE", "DISTRICT", "FACILITY"}
    qc = {r["assay"]: r for r in sets[0]}
    assert qc["CD4"]["missing_patient_key"] == qc["CD4"]["missing_event_date"] == 1
    assert qc["CD4"]["unparsed_cd4"] == qc["CD4"]["negative_cd4"] == 1
    assert qc["TBLAM"]["unmapped_results"] == qc["CRAG"]["unmapped_specimens"] == 1
    assert query(sql) == sets
    assert before == {t: sql.scalar(f"SELECT COUNT_BIG(*) FROM dbo.[{t}]") for t in before}
    profile = run(sql, sandbox_script("00_profile_sources.sql", sql.database))
    assert len(profile) == 6 and "synthetic-a" not in repr(profile)


def test_ad_sql_months_do_not_sum_distinct_patients_and_keys_are_case_sensitive(ad_sql):
    sql = ad_sql
    add(sql, "CD4", "Case", "100", "2026-09-30")
    add(sql, "CD4", "Case", "200", "2026-10-01")
    add(sql, "CD4", "case", "100", "2026-10-01")
    add(sql, "TBLam", "Case", "POS", "2026-09-30")
    sets = query(sql, changes={"PeriodStart": "'20260901'"})
    assert totals(sets)[0]["cd4_patients"] == 2
    assert totals(sets)[0]["cd4_low_numeric_patients"] == 1
    months = totals(sets, "MONTH")
    assert [r["cd4_patients"] for r in months] == [1, 2]
    assert [r["low_cd4_lam_positive"] for r in months] == [1, 0]


@pytest.mark.parametrize("group,expected", [("LT15", 1), ("GE15", 1)])
def test_ad_sql_age_filters_exclude_unknown_and_negative_ages(ad_sql, group, expected):
    for patient, age in (("young", 14), ("adult", 15), ("unknown", None), ("bad", -1)):
        add(ad_sql, "CD4", patient, "100", age=age)
    assert totals(query(ad_sql, changes={"AgeGroup": f"'{group}'"}))[0]["cd4_patients"] == expected


def test_ad_sql_empty_scope_and_zero_denominators(ad_sql):
    row = totals(query(ad_sql))[0]
    assert row["cd4_patients"] == 0 and row["pct_cd4_low"] is None
    add(ad_sql, "CD4", "synthetic-invalid", "not numeric")
    row = totals(query(ad_sql))[0]
    assert row["cd4_patients"] == 1 and row["cd4_numeric_result_patients"] == 0
    assert row["pct_cd4_low"] is None and row["pct_lam_positive"] is None


def test_ad_sql_explicit_key_date_and_cd4_column_have_no_fallback(ad_sql):
    add(ad_sql, "CD4", "encrypted-cd4", "300", "2026-11-01", unique="common-key")
    ad_sql.execute("UPDATE dbo.CD4 SET SpecimenDatetime = '20261015', PoCCD4Count = '100';")
    add(ad_sql, "CD4", "missing-unique-key", "100")
    add(ad_sql, "TBLam", "encrypted-lam", "POS", unique="common-key")
    row = totals(query(ad_sql, changes={"PatientKeyColumn": "'UNIQUEID'",
                 "DateColumn": "'SpecimenDatetime'", "CD4Column": "'PoCCD4Count'"}))[0]
    assert row["cd4_patients"] == row["cd4_low_numeric_patients"] == row["low_cd4_lam_positive"] == 1
    assert totals(query(ad_sql))[0]["low_cd4_lam_positive"] == 0


def test_ad_sql_latest_invalid_rows_and_geography_filter_are_explicit(ad_sql):
    add(ad_sql, "CD4", "synthetic-a", "100", province="North")
    add(ad_sql, "CD4", "synthetic-b", "100", province="South")
    add(ad_sql, "TBLam", "synthetic-a", "POS", "2026-10-01", province="North")
    add(ad_sql, "TBLam", "synthetic-a", "NEG", province="North", rejected=True)
    add(ad_sql, "Cryptococcus", "synthetic-a", "pos", province="North", specimen="S")
    sets = query(ad_sql, changes={"Province": "N'North'", "District": "N'District'", "FacilityCode": "N'US1'"})
    row = totals(sets)[0]
    assert row["cd4_patients"] == 1
    assert row["low_cd4_with_lam_result"] == row["low_cd4_lam_positive"] == 0
    assert row["low_cd4_with_serum_result"] == 0  # exact map: pos is not POS
    assert {r["assay"]: r for r in sets[0]}["CRAG"]["unmapped_results"] == 1


@pytest.mark.parametrize("changes,code", [
    ({"AcceptCandidateRules": "0"}, "51001"),
    ({"PeriodStart": "NULL"}, "51002"),
    ({"PeriodEndExclusive": "'20261001'"}, "51002"),
    ({"PatientKeyColumn": "'HOSPID'"}, "51003"),
    ({"DateColumn": "'EPTS_DATETIME'"}, "51004"),
    ({"CD4Column": "'CD4Percentage'"}, "51005"),
    ({"AgeGroup": "'bad'"}, "51006"),
    ({"LowCD4Threshold": "0"}, "51007"),
])
def test_ad_sql_configuration_refuses_unsupported_choices(ad_sql, changes, code):
    import pyodbc
    with pytest.raises(pyodbc.Error, match=code):
        query(ad_sql, changes=changes)


def test_ad_sql_requires_code_maps_and_unique_row_ids(ad_sql):
    import pyodbc
    with pytest.raises(pyodbc.Error, match="51008"):
        query(ad_sql, mappings=False)
    add(ad_sql, "CD4", "synthetic-a", "100")
    ad_sql.execute("SET IDENTITY_INSERT dbo.CD4 ON; INSERT dbo.CD4 (id) VALUES (1); SET IDENTITY_INSERT dbo.CD4 OFF;")
    with pytest.raises(pyodbc.Error, match="51009"):
        query(ad_sql)
