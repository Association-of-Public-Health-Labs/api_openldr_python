/* AD-01 CANDIDATE, not yet a certified reproduction of Power BI measures.
   See ../../docs/ad-dashboard-indicators.md before configuring/running.
   Reads dbo.CD4, dbo.TBLam, dbo.Cryptococcus; writes session temp tables only.
   SQL Server 2014 / compatibility 120. No NOLOCK, dynamic SQL or patient output.
   Run the whole script in one connection; it may be rerun in that session. */
USE [HivAdvancedDisease];
GO
IF DB_NAME() <> N'HivAdvancedDisease'
    THROW 51000, 'Unexpected AD database', 1;
SET NOCOUNT ON;

-- BEGIN CONFIGURATION: deliberately refuses execution until choices are made.
DECLARE @PeriodStart datetime = NULL;
DECLARE @PeriodEndExclusive datetime = NULL;
DECLARE @PatientKeyColumn sysname = NULL; -- EncryptedPatientID or UNIQUEID; no fallback
DECLARE @DateColumn sysname = NULL; -- RegisteredDateTime, SpecimenDatetime, AuthorisedDateTime
DECLARE @CD4Column sysname = NULL; -- CD4Count, PoCCD4Count, CD4FinalResult (absolute cells)
DECLARE @AcceptCandidateRules bit = 0; -- acknowledges the documented provisional cohort
DECLARE @Province nvarchar(80) = NULL;
DECLARE @District nvarchar(80) = NULL;
DECLARE @FacilityCode nvarchar(80) = NULL;
DECLARE @AgeGroup varchar(8) = NULL; -- NULL = all including unknown; LT15 / GE15
DECLARE @LowCD4Threshold decimal(18,4) = 200; -- visual label: <200; confirm units/paediatric rules

DECLARE @ResultMap TABLE (
    assay varchar(5) NOT NULL CHECK (assay IN ('TBLAM', 'CRAG')),
    raw_result nvarchar(80) COLLATE Latin1_General_100_BIN2 NOT NULL,
    result_class varchar(16) NOT NULL CHECK (result_class IN ('POSITIVE', 'NEGATIVE', 'INDETERMINATE', 'INVALID')),
    PRIMARY KEY (assay, raw_result)
);
DECLARE @SpecimenMap TABLE (
    hl7_code varchar(10) COLLATE Latin1_General_100_BIN2 NOT NULL,
    lims_code varchar(10) COLLATE Latin1_General_100_BIN2 NOT NULL,
    specimen_kind varchar(8) NOT NULL CHECK (specimen_kind IN ('SERUM', 'CSF', 'OTHER')),
    PRIMARY KEY (hl7_code, lims_code)
);
-- Insert APPROVED exact, trimmed result codes and specimen code pairs here.
-- Blank source specimen codes use ''. No production code values are presumed.
-- END CONFIGURATION

IF @AcceptCandidateRules <> 1 OR @AcceptCandidateRules IS NULL
    THROW 51001, 'Review and acknowledge the candidate cohort rules first', 1;
IF @PeriodStart IS NULL OR @PeriodEndExclusive IS NULL OR @PeriodStart >= @PeriodEndExclusive
    THROW 51002, 'Specify a nonempty half-open date interval', 1;
IF @PatientKeyColumn IS NULL OR @PatientKeyColumn NOT IN ('EncryptedPatientID', 'UNIQUEID')
    THROW 51003, 'Select and validate one common patient key across all sources', 1;
IF @DateColumn IS NULL OR @DateColumn NOT IN ('RegisteredDateTime', 'SpecimenDatetime', 'AuthorisedDateTime')
    THROW 51004, 'Select one explicit event date without fallback', 1;
IF @CD4Column IS NULL OR @CD4Column NOT IN ('CD4Count', 'PoCCD4Count', 'CD4FinalResult')
    THROW 51005, 'Select and validate an absolute CD4 result column', 1;
IF @AgeGroup IS NOT NULL AND @AgeGroup NOT IN ('LT15', 'GE15')
    THROW 51006, 'Unknown age filter', 1;
IF @LowCD4Threshold IS NULL OR @LowCD4Threshold <= 0
    THROW 51007, 'Specify a positive absolute CD4 threshold', 1;
IF NOT EXISTS (SELECT 1 FROM @ResultMap WHERE assay = 'TBLAM')
   OR NOT EXISTS (SELECT 1 FROM @ResultMap WHERE assay = 'CRAG')
   OR NOT EXISTS (SELECT 1 FROM @SpecimenMap WHERE specimen_kind = 'SERUM')
   OR NOT EXISTS (SELECT 1 FROM @SpecimenMap WHERE specimen_kind = 'CSF')
    THROW 51008, 'Supply validated result and serum/CSF specimen mappings', 1;
IF EXISTS (SELECT id FROM dbo.CD4 GROUP BY id HAVING COUNT_BIG(*) > 1)
   OR EXISTS (SELECT id FROM dbo.TBLam GROUP BY id HAVING COUNT_BIG(*) > 1)
   OR EXISTS (SELECT id FROM dbo.Cryptococcus GROUP BY id HAVING COUNT_BIG(*) > 1)
    THROW 51009, 'Source id is not unique; deterministic version selection requires review', 1;

IF OBJECT_ID('tempdb..#ADRaw') IS NOT NULL DROP TABLE #ADRaw;
IF OBJECT_ID('tempdb..#ADLatest') IS NOT NULL DROP TABLE #ADLatest;
IF OBJECT_ID('tempdb..#ADCohort') IS NOT NULL DROP TABLE #ADCohort;

;WITH sources AS (
    SELECT 'CD4' AS assay, id,
           CASE @PatientKeyColumn WHEN 'EncryptedPatientID' THEN EncryptedPatientID ELSE UNIQUEID END AS patient_key,
           CASE @DateColumn WHEN 'RegisteredDateTime' THEN RegisteredDateTime WHEN 'SpecimenDatetime' THEN SpecimenDatetime ELSE AuthorisedDateTime END AS event_date,
           RequestingProvinceName AS province, RequestingDistrictName AS district, RequestingFacilityCode AS facility_code,
           AgeInYears,
           CASE @CD4Column WHEN 'CD4Count' THEN CD4Count WHEN 'PoCCD4Count' THEN PoCCD4Count ELSE CD4FinalResult END AS raw_result,
           HL7SpecimenSourceCode, LIMSSpecimenSourceCode, LIMSRejectionCode, LIMSRejectionDesc
    FROM dbo.CD4
    UNION ALL
    SELECT 'TBLAM', id,
           CASE @PatientKeyColumn WHEN 'EncryptedPatientID' THEN EncryptedPatientID ELSE UNIQUEID END,
           CASE @DateColumn WHEN 'RegisteredDateTime' THEN RegisteredDateTime WHEN 'SpecimenDatetime' THEN SpecimenDatetime ELSE AuthorisedDateTime END,
           RequestingProvinceName, RequestingDistrictName, RequestingFacilityCode,
           AgeInYears, TBLAMResult, HL7SpecimenSourceCode, LIMSSpecimenSourceCode, LIMSRejectionCode, LIMSRejectionDesc
    FROM dbo.TBLam
    UNION ALL
    SELECT 'CRAG', id,
           CASE @PatientKeyColumn WHEN 'EncryptedPatientID' THEN EncryptedPatientID ELSE UNIQUEID END,
           CASE @DateColumn WHEN 'RegisteredDateTime' THEN RegisteredDateTime WHEN 'SpecimenDatetime' THEN SpecimenDatetime ELSE AuthorisedDateTime END,
           RequestingProvinceName, RequestingDistrictName, RequestingFacilityCode,
           AgeInYears, CryptoFinalResult, HL7SpecimenSourceCode, LIMSSpecimenSourceCode, LIMSRejectionCode, LIMSRejectionDesc
    FROM dbo.Cryptococcus
)
SELECT s.assay, s.id,
       NULLIF(LTRIM(RTRIM(s.patient_key)), '') COLLATE Latin1_General_100_BIN2 AS patient_key,
       s.event_date, s.province, s.district, s.facility_code, s.AgeInYears,
       NULLIF(LTRIM(RTRIM(s.raw_result)), '') AS raw_result,
       TRY_CONVERT(decimal(18,4), NULLIF(LTRIM(RTRIM(s.raw_result)), '')) AS numeric_result,
       CASE WHEN NULLIF(LTRIM(RTRIM(s.LIMSRejectionCode)), '') IS NOT NULL
                  OR NULLIF(LTRIM(RTRIM(s.LIMSRejectionDesc)), '') IS NOT NULL THEN 1 ELSE 0 END AS rejected,
       r.result_class,
       CASE WHEN s.assay = 'CRAG' THEN COALESCE(m.specimen_kind, 'UNMAPPED') ELSE '' END AS specimen_kind
INTO #ADRaw
FROM sources s
LEFT JOIN @ResultMap r ON r.assay = s.assay
    AND r.raw_result = LTRIM(RTRIM(s.raw_result)) COLLATE Latin1_General_100_BIN2
LEFT JOIN @SpecimenMap m ON m.hl7_code = COALESCE(LTRIM(RTRIM(s.HL7SpecimenSourceCode)), '') COLLATE Latin1_General_100_BIN2
    AND m.lims_code = COALESCE(LTRIM(RTRIM(s.LIMSSpecimenSourceCode)), '') COLLATE Latin1_General_100_BIN2
WHERE (@Province IS NULL OR s.province = @Province)
  AND (@District IS NULL OR s.district = @District)
  AND (@FacilityCode IS NULL OR s.facility_code = @FacilityCode);

/* QC covers geography-selected source rows, BEFORE period/age filtering.
   Identity coverage does not prove that keys link the same person across systems. */
SELECT assay, COUNT_BIG(*) AS source_rows,
       SUM(CONVERT(bigint, CASE WHEN patient_key IS NULL THEN 1 ELSE 0 END)) AS missing_patient_key,
       SUM(CONVERT(bigint, CASE WHEN event_date IS NULL THEN 1 ELSE 0 END)) AS missing_event_date,
       SUM(CONVERT(bigint, CASE WHEN AgeInYears IS NULL OR AgeInYears < 0 THEN 1 ELSE 0 END)) AS unknown_age,
       SUM(CONVERT(bigint, rejected)) AS rejected_rows,
       SUM(CONVERT(bigint, CASE WHEN assay = 'CD4' AND raw_result IS NOT NULL AND numeric_result IS NULL THEN 1 ELSE 0 END)) AS unparsed_cd4,
       SUM(CONVERT(bigint, CASE WHEN assay = 'CD4' AND numeric_result < 0 THEN 1 ELSE 0 END)) AS negative_cd4,
       SUM(CONVERT(bigint, CASE WHEN assay <> 'CD4' AND result_class IS NULL THEN 1 ELSE 0 END)) AS unmapped_results,
       SUM(CONVERT(bigint, CASE WHEN specimen_kind = 'UNMAPPED' THEN 1 ELSE 0 END)) AS unmapped_specimens
FROM #ADRaw GROUP BY assay ORDER BY assay;

/* One latest row per person/assay/specimen per entire period AND per month.
   Filters precede selection. Latest invalid/rejected row supersedes earlier valid
   rows; this is a proposed rule, not inferred from Power BI. No cross-assay fanout. */
;WITH ranked AS (
    SELECT r.*, scope.scope_kind, scope.month_start,
           ROW_NUMBER() OVER (
               PARTITION BY scope.scope_kind, scope.month_start, r.assay, r.specimen_kind, r.patient_key
               ORDER BY r.event_date DESC, r.id DESC
           ) AS version_rank
    FROM #ADRaw r
    CROSS APPLY (VALUES ('PERIOD', CAST(NULL AS date)),
                        ('MONTH', DATEFROMPARTS(YEAR(r.event_date), MONTH(r.event_date), 1))) scope(scope_kind, month_start)
    WHERE r.patient_key IS NOT NULL AND r.event_date >= @PeriodStart AND r.event_date < @PeriodEndExclusive
      AND (@AgeGroup IS NULL OR (@AgeGroup = 'LT15' AND r.AgeInYears >= 0 AND r.AgeInYears < 15)
                              OR (@AgeGroup = 'GE15' AND r.AgeInYears >= 15))
)
SELECT * INTO #ADLatest FROM ranked WHERE version_rank = 1;

SELECT c.scope_kind, c.month_start, c.province, c.district, c.facility_code,
       CASE WHEN c.rejected = 0 AND c.numeric_result >= 0 THEN 1 ELSE 0 END AS cd4_numeric,
       CASE WHEN c.rejected = 0 AND c.numeric_result >= 0 AND c.numeric_result < @LowCD4Threshold THEN 1 ELSE 0 END AS cd4_low,
       CASE WHEN l.rejected = 0 AND l.result_class IN ('POSITIVE', 'NEGATIVE') THEN 1 ELSE 0 END AS lam_result,
       CASE WHEN l.rejected = 0 AND l.result_class = 'POSITIVE' THEN 1 ELSE 0 END AS lam_positive,
       CASE WHEN s.rejected = 0 AND s.result_class IN ('POSITIVE', 'NEGATIVE') THEN 1 ELSE 0 END AS serum_result,
       CASE WHEN s.rejected = 0 AND s.result_class = 'POSITIVE' THEN 1 ELSE 0 END AS serum_positive,
       CASE WHEN f.rejected = 0 AND f.result_class IN ('POSITIVE', 'NEGATIVE') THEN 1 ELSE 0 END AS csf_result
INTO #ADCohort
FROM #ADLatest c
LEFT JOIN #ADLatest l ON l.assay = 'TBLAM' AND l.patient_key = c.patient_key AND l.scope_kind = c.scope_kind
    AND (l.month_start = c.month_start OR (l.month_start IS NULL AND c.month_start IS NULL))
LEFT JOIN #ADLatest s ON s.assay = 'CRAG' AND s.specimen_kind = 'SERUM' AND s.patient_key = c.patient_key AND s.scope_kind = c.scope_kind
    AND (s.month_start = c.month_start OR (s.month_start IS NULL AND c.month_start IS NULL))
LEFT JOIN #ADLatest f ON f.assay = 'CRAG' AND f.specimen_kind = 'CSF' AND f.patient_key = c.patient_key AND f.scope_kind = c.scope_kind
    AND (f.month_start = c.month_start OR (f.month_start IS NULL AND c.month_start IS NULL))
WHERE c.assay = 'CD4';

/* Metadata is part of the contract, not an assertion of Power BI parity. */
SELECT 'CANDIDATE_NOT_POWERBI_CERTIFIED' AS contract_status, @PeriodStart AS period_start,
       @PeriodEndExclusive AS period_end_exclusive, @DateColumn AS date_column,
       @PatientKeyColumn AS patient_key_column, @CD4Column AS cd4_column,
       @LowCD4Threshold AS low_threshold, 'Requesting' AS geography,
       'SAME_SELECTED_PERIOD_OR_MONTH_NO_CAUSAL_ORDER' AS linkage_rule;

;WITH counts AS (
    SELECT scope_kind, month_start, GROUPING(province) AS is_total,
           CASE WHEN GROUPING(province) = 1 THEN 'TOTAL'
                WHEN GROUPING(district) = 1 THEN 'PROVINCE'
                WHEN GROUPING(facility_code) = 1 THEN 'DISTRICT' ELSE 'FACILITY' END AS geography_level,
           province, district, facility_code,
           COUNT_BIG(*) AS cd4_patients,
           SUM(CONVERT(bigint, cd4_numeric)) AS cd4_numeric_result_patients,
           SUM(CONVERT(bigint, cd4_low)) AS cd4_low_numeric_patients,
           SUM(CONVERT(bigint, cd4_low * lam_result)) AS low_cd4_with_lam_result,
           SUM(CONVERT(bigint, cd4_low * lam_positive)) AS low_cd4_lam_positive,
           SUM(CONVERT(bigint, cd4_low * serum_result)) AS low_cd4_with_serum_result,
           SUM(CONVERT(bigint, cd4_low * serum_positive)) AS low_cd4_serum_positive,
           SUM(CONVERT(bigint, cd4_low * serum_positive * csf_result)) AS serum_positive_with_csf_result
    FROM #ADCohort
    GROUP BY GROUPING SETS ((scope_kind, month_start, province, district, facility_code),
                           (scope_kind, month_start, province, district),
                           (scope_kind, month_start, province), (scope_kind, month_start))
    UNION ALL
    SELECT 'PERIOD', NULL, 1, 'TOTAL', NULL, NULL, NULL, 0, 0, 0, 0, 0, 0, 0, 0
    WHERE NOT EXISTS (SELECT 1 FROM #ADCohort)
)
SELECT *,
       CAST(100.0 * cd4_numeric_result_patients / NULLIF(cd4_patients, 0) AS decimal(9,2)) AS pct_cd4_numeric,
       CAST(100.0 * cd4_low_numeric_patients / NULLIF(cd4_numeric_result_patients, 0) AS decimal(9,2)) AS pct_cd4_low,
       CAST(100.0 * low_cd4_with_lam_result / NULLIF(cd4_low_numeric_patients, 0) AS decimal(9,2)) AS pct_lam_coverage_candidate,
       CAST(100.0 * low_cd4_lam_positive / NULLIF(low_cd4_with_lam_result, 0) AS decimal(9,2)) AS pct_lam_positive,
       CAST(100.0 * low_cd4_with_serum_result / NULLIF(cd4_low_numeric_patients, 0) AS decimal(9,2)) AS pct_serum_coverage_candidate,
       CAST(100.0 * low_cd4_serum_positive / NULLIF(low_cd4_with_serum_result, 0) AS decimal(9,2)) AS pct_serum_positive,
       CAST(100.0 * serum_positive_with_csf_result / NULLIF(low_cd4_serum_positive, 0) AS decimal(9,2)) AS pct_csf_candidate
FROM counts ORDER BY scope_kind, month_start, is_total DESC, province, district, facility_code;

DROP TABLE #ADCohort;
DROP TABLE #ADLatest;
DROP TABLE #ADRaw;
