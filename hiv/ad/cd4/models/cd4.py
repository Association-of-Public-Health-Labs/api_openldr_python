"""Read-only Core projection of the supplied dbo.CD4 schema in the AD bind.

The source DDL declares IDENTITY but no primary key. A Core table avoids
inventing an ORM identity or including this existing source in db.create_all.
Services check selected row IDs before deterministic version selection.
"""
from sqlalchemy import Boolean, CHAR, Column, DateTime, Float, Identity, Integer, MetaData, String, Table
from sqlalchemy.dialects.mssql import TINYINT


# Complete read-only mapping of the supplied source DDL. Never create_all here.
_varchar = {
    5: "LOCATION WARD NATIONALITY REFDRCODE MEDAID",
    16: "INITIALS",
    20: "TELHOME TELWORK MOBILE",
    23: "BILLACCNO",
    25: "DOBType HealthcareNo",
    26: "RequestID HOSPID NATIONALID MEDAIDNO",
    31: "UNIQUEID SURNAME FIRSTNAME",
    41: "REFDR",
    50: "UUID",
    56: "REFNO",
    60: "EMAIL",
    80: """LIMSPanelCode LIMSPanelDesc LIMSRejectionCode LIMSRejectionDesc
    CD3Count CD3Percentage CD4Count CD4Percentage THelperSuppressorRatio Remarks
    PoCCD4Count PoCCD4Percentage PoCCD4Percentage2 PoCRemarks CD4FinalResult
    Versionstamp LIMSVersionstamp LOINCPanelCode LIMSFacilityCode LIMSFacilityName
    LIMSProvinceName LIMSDistrictName RequestingFacilityCode RequestingFacilityName
    RequestingProvinceName RequestingDistrictName ReceivingFacilityCode ReceivingFacilityName
    ReceivingProvinceName ReceivingDistrictName TestingFacilityCode TestingFacilityName
    testingProvinceName TestingDistrictName LIMSPointOfCareDesc RequestTypeCode
    ICD10ClinicalInfoCodes ClinicalInfo HL7SpecimenSourceCode LIMSSpecimenSourceCode
    LIMSSpecimenSourceDesc HL7SpecimenSiteCode LIMSSpecimenSiteCode LIMSSpecimenSiteDesc
    HL7SectionCode RegisteredBy TestedBy AuthorisedBy EncryptedPatientID AttendingDoctor
    ReferringRequestID Therapy LIMSAnalyzerCode""",
    100: "EPTS",
    250: "OrderingNotes",
}
cd4_data = Table("CD4", MetaData(), Column("id", Integer, Identity(), nullable=False),
    *(Column(name, String(length)) for length, names in _varchar.items() for name in names.split()),
    Column("ControlBeadAbsoluteCount ", String(80), key="ControlBeadAbsoluteCount"),
    *(Column(name, DateTime) for name in """REGISTEREDDATE DOB AuthorisedDateTime
    SpecimenDatetime RegisteredDateTime ReceivedDateTime AnalysisDateTime DateTimeStamp
    LIMSDateTimeStamp AdmitAttendDateTime CreatedAt EPTS_DATETIME""".split()),
    *(Column(name, Integer) for name in "OBRSetID AgeInYears AgeInDays TargetTimeDays TargetTimeMins".split()),
    *(Column(name, Float) for name in "CollectionVolume WorkUnits CostUnits".split()),
    *(Column(name, CHAR(1)) for name in "HL7SexCode HL7PriorityCode HL7ResultStatusCode HL7EthnicGroupCode HL7PatientClassCode".split()),
    Column("Deceased", Boolean), Column("Newborn", Boolean), Column("Repeated", TINYINT),
    schema="dbo")
