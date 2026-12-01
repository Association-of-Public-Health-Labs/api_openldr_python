"""Read-only Core projection of the supplied dbo.CD4 schema in the AD bind.

The source DDL declares IDENTITY but no primary key. A Core table avoids
inventing an ORM identity or including this existing source in db.create_all.
Services check selected row IDs before deterministic version selection.
"""
from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table


cd4_data = Table(
    "CD4", MetaData(),
    Column("id", Integer, nullable=False),
    Column("EncryptedPatientID", String(80)),
    Column("RegisteredDateTime", DateTime),
    Column("CD4Count", String(80)),
    Column("AgeInYears", Integer),
    Column("RequestingProvinceName", String(80)),
    Column("RequestingDistrictName", String(80)),
    Column("RequestingFacilityCode", String(80)),
    Column("LIMSRejectionCode", String(80)),
    Column("LIMSRejectionDesc", String(80)),
    schema="dbo",
)
