/* AD-01: read-only inventory. Run manually on the intended database.
   No patient identifiers, free clinical text or patient records are returned.
   Result/specimen codes are returned only as grouped frequencies.
   This can scan three large tables: agree a maintenance window first.
   SQL Server 2014 / compatibility 120. No persistent objects are created. */
USE [HivAdvancedDisease];
GO
IF DB_NAME() <> N'HivAdvancedDisease'
    THROW 51000, 'Unexpected AD database', 1;
SET NOCOUNT ON;

SELECT t.name AS table_name, c.name AS column_name, ty.name AS sql_type,
       c.max_length, c.is_nullable
FROM sys.tables t
JOIN sys.schemas s ON s.schema_id = t.schema_id
JOIN sys.columns c ON c.object_id = t.object_id
JOIN sys.types ty ON ty.user_type_id = c.user_type_id
WHERE s.name = N'dbo' AND t.name IN (N'CD4', N'TBLam', N'Cryptococcus')
ORDER BY t.name, c.column_id;

;WITH coverage AS (
    SELECT 'CD4' AS assay, RequestID, EncryptedPatientID, UNIQUEID,
           RegisteredDateTime, AuthorisedDateTime, SpecimenDatetime,
           RequestingFacilityCode, AgeInYears FROM dbo.CD4
    UNION ALL
    SELECT 'TBLAM', RequestID, EncryptedPatientID, UNIQUEID,
           RegisteredDateTime, AuthorisedDateTime, SpecimenDatetime,
           RequestingFacilityCode, AgeInYears FROM dbo.TBLam
    UNION ALL
    SELECT 'CRAG', RequestID, EncryptedPatientID, UNIQUEID,
           RegisteredDateTime, AuthorisedDateTime, SpecimenDatetime,
           RequestingFacilityCode, AgeInYears FROM dbo.Cryptococcus
)
SELECT assay, COUNT_BIG(*) AS source_rows,
       SUM(CONVERT(bigint, CASE WHEN NULLIF(LTRIM(RTRIM(RequestID)), '') IS NULL THEN 1 ELSE 0 END)) AS missing_request_id,
       SUM(CONVERT(bigint, CASE WHEN NULLIF(LTRIM(RTRIM(EncryptedPatientID)), '') IS NULL THEN 1 ELSE 0 END)) AS missing_encrypted_id,
       SUM(CONVERT(bigint, CASE WHEN NULLIF(LTRIM(RTRIM(UNIQUEID)), '') IS NULL THEN 1 ELSE 0 END)) AS missing_unique_id,
       SUM(CONVERT(bigint, CASE WHEN RegisteredDateTime IS NULL THEN 1 ELSE 0 END)) AS missing_registered_date,
       SUM(CONVERT(bigint, CASE WHEN AuthorisedDateTime IS NULL THEN 1 ELSE 0 END)) AS missing_authorised_date,
       SUM(CONVERT(bigint, CASE WHEN SpecimenDatetime IS NULL THEN 1 ELSE 0 END)) AS missing_specimen_date,
       SUM(CONVERT(bigint, CASE WHEN NULLIF(LTRIM(RTRIM(RequestingFacilityCode)), '') IS NULL THEN 1 ELSE 0 END)) AS missing_requesting_facility,
       SUM(CONVERT(bigint, CASE WHEN AgeInYears IS NULL OR AgeInYears < 0 THEN 1 ELSE 0 END)) AS unknown_age,
       MIN(RegisteredDateTime) AS first_registered_date,
       MAX(RegisteredDateTime) AS last_registered_date
FROM coverage GROUP BY assay ORDER BY assay;

/* Duplicate RequestIDs are reported as counts, never as identifiers.
   Repeated RequestID may be a panel/version: do not delete or deduplicate blindly. */
;WITH requests AS (
    SELECT 'CD4' AS assay, RequestID FROM dbo.CD4
    UNION ALL SELECT 'TBLAM', RequestID FROM dbo.TBLam
    UNION ALL SELECT 'CRAG', RequestID FROM dbo.Cryptococcus
), duplicates AS (
    SELECT assay, RequestID, COUNT_BIG(*) AS versions
    FROM requests WHERE NULLIF(LTRIM(RTRIM(RequestID)), '') IS NOT NULL
    GROUP BY assay, RequestID HAVING COUNT_BIG(*) > 1
)
SELECT assay, COUNT_BIG(*) AS repeated_request_ids, SUM(versions) AS rows_in_repeated_requests
FROM duplicates GROUP BY assay;

/* Numeric parsing is exact: qualifiers, units and comma formats need an
   approved rule. Never strip '<' from '<200' or silently convert invalid to 0. */
SELECT v.result_column,
       COUNT_BIG(*) AS source_rows,
       SUM(CONVERT(bigint, CASE WHEN NULLIF(LTRIM(RTRIM(v.result)), '') IS NOT NULL THEN 1 ELSE 0 END)) AS nonblank_results,
       SUM(CONVERT(bigint, CASE WHEN TRY_CONVERT(decimal(18,4), NULLIF(LTRIM(RTRIM(v.result)), '')) IS NOT NULL THEN 1 ELSE 0 END)) AS numeric_results,
       SUM(CONVERT(bigint, CASE WHEN TRY_CONVERT(decimal(18,4), NULLIF(LTRIM(RTRIM(v.result)), '')) < 0 THEN 1 ELSE 0 END)) AS negative_numeric_results
FROM dbo.CD4 c CROSS APPLY (VALUES
    ('CD4Count', c.CD4Count), ('PoCCD4Count', c.PoCCD4Count),
    ('CD4FinalResult', c.CD4FinalResult)
) v(result_column, result)
GROUP BY v.result_column;

/* Exact, case-sensitive codes for the explicit classification maps in 01. */
;WITH codes AS (
    SELECT 'TBLAM' AS assay,
           NULLIF(LTRIM(RTRIM(TBLAMResult)), '') COLLATE Latin1_General_100_BIN2 AS raw_result,
           HL7SpecimenSourceCode, LIMSSpecimenSourceCode
    FROM dbo.TBLam
    UNION ALL
    SELECT 'CRAG', NULLIF(LTRIM(RTRIM(CryptoFinalResult)), '') COLLATE Latin1_General_100_BIN2,
           HL7SpecimenSourceCode, LIMSSpecimenSourceCode FROM dbo.Cryptococcus
)
SELECT assay, raw_result, HL7SpecimenSourceCode, LIMSSpecimenSourceCode, COUNT_BIG(*) AS source_rows
FROM codes
GROUP BY assay, raw_result, HL7SpecimenSourceCode, LIMSSpecimenSourceCode
ORDER BY assay, source_rows DESC;

SELECT 'CD4' AS assay, COUNT_BIG(*) AS duplicate_id_groups
FROM (SELECT id FROM dbo.CD4 GROUP BY id HAVING COUNT_BIG(*) > 1) d
UNION ALL
SELECT 'TBLAM', COUNT_BIG(*) FROM (SELECT id FROM dbo.TBLam GROUP BY id HAVING COUNT_BIG(*) > 1) d
UNION ALL
SELECT 'CRAG', COUNT_BIG(*) FROM (SELECT id FROM dbo.Cryptococcus GROUP BY id HAVING COUNT_BIG(*) > 1) d;
