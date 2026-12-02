# utilities/swagger.py
from copy import deepcopy
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from auth.roles import CANONICAL_ROLES
from hiv.ad.cd4.swagger import AD_DEFINITIONS, AD_PARAMETERS
from utilities.api_version import API_VERSION
from hiv.vl.swagger_dimensions import VL_DIMENSION_DEFINITIONS

_SWAGGER_PROFILES = {
    "izi": ("localhost:5000", ("http", "https")),
    "dev": ("dev.openldr.org.mz", ("https", "http")),
    "prod": ("api.openldr.org.mz", ("https", "http")),
}
_PROFILE_NAMES = {
    "izi": "izi", "local": "izi", "test": "izi",
    "dev": "dev", "development": "dev",
    "prod": "prod", "production": "prod", "master": "prod", "main": "prod",
}
_BRANCH_PROFILES = {"izi": "izi", "dev": "dev", "master": "prod", "main": "prod",
                    "prod": "prod", "production": "prod"}

_BASE_SWAGGER_TEMPLATE = {
    "swagger": "2.0",
    "info": {
        "title": "OpenLDR Analytics API",
        "description": (
            "OpenLDR epidemiological and laboratory reporting API."
            f"\n\n## What's new in {API_VERSION}\n\n"
            "- CD4 rejection_reasons/ now groups equivalent reasons by family in "
            "laboratories and facilities. One row per location/family with "
            "rejection_group; rejection_code/rejection_reason now contain the "
            "representative family values. Original pairs and counts are in "
            "source_reasons. This is a breaking change for these two CD4 reports. "
            "RegisteredDateTime, filters and authorization remain unchanged. "
            "Blank/NULL pairs are not rejections; unmapped codes stay in other "
            "with their source details. No new migration.\n"
            "- Six new VL test-count reports: tested_samples_by_specimen_type/ and "
            "tested_samples_by_equipment/ in summary, facilities and laboratories. "
            "AnalysisDateTime and whole inclusive days are internal rules. Shared "
            "groups include SAT disambiguation by specimen description, requested "
            "equipment families, and explicit other/unknown/inconsistent buckets. "
            "These VL reports from 4.1.0 remain unchanged.\n"
            "- CD4 follows the production summary/facilities/laboratories structure. "
            "Provide only interval_dates and relevant location/lab filters. Blank "
            "province means all source provinces, including zero-event locations. "
            "Geographic drill-down follows province/district selections automatically. "
            "Date-basis, age-group and disaggregation selectors are removed from CD4 "
            "requests: this is a breaking CD4-only contract change.\n"
            "- Fixed internal dates: registered/rejected reports use RegisteredDateTime; "
            "tested reports use AnalysisDateTime; validated and TAT reports use "
            "AuthorisedDateTime. Reports include monthly series, sex, age, specimen "
            "type, CD4 ranges, rejection reasons, TAT and geographic map data. "
            "Samples count source records; existing distinct-patient summaries remain "
            "separate. CD4FinalResult only; low <200 cells/mm3, not copies/ml or positivity.\n"
            "- Patient populations use by_facility/, tested_by_facility/ and "
            "validated_by_facility/ under /hiv/ad/cd4/patients/, each with a fixed "
            "date policy. AD plus patientData under Clerk enforcement, Admin in "
            "legacy mode; never cached, successful access audited. No new SQL migration.\n"
            "- AD access preparation: the Clerk dashboard ad is explicit and "
            "independent of patientData/admin. Services retain vl/eid/tb only, "
            "and the initial permission migration does not grant ad. Usage "
            "events and reports accept ad. No clinical AD endpoints are published yet.\n"
            "- API documentation selects the izi/dev/production host and schemes "
            "from the checkout branch at startup. OPENLDR_ENV selects an explicit "
            "profile; SWAGGER_HOST and SWAGGER_SCHEMES override individual values. "
            "Login uses credentials and the Clerk webhook uses Svix "
            "headers; neither requires a Bearer token. The documented endpoints "
            "remain visible to everyone; data access always requires authorization.\n"
            "- The usage/audit SQL migration verifies its target database and "
            "existing columns, keys, defaults and indexes before deployment. "
            "Incompatible structures require manual review. Reapplication "
            "preserves existing events. See docs/sqlserver-validation.md.\n"
            "- With PERMISSIONS_ENFORCED=1, verified Clerk openldr claims govern "
            "dashboards (vl, eid, tb, ad), patientData and admin independently of the "
            "stored role. The local account must exist and be active on every "
            "request, before queries or cache. Missing permissions give no access. "
            "With enforcement off, persisted dashboard roles remain authoritative. "
            "See docs/access-control.md for both access matrices.\n"
            "- Enforced patient searches and TB patient drill-downs require the "
            "dashboard and patientData=true. Shared dictionaries require any "
            "dashboard; human suggestions follow their dashboard/family.\n"
            "- In enforced mode, local password login accepts only configured "
            "service accounts (API_SERVICE_ACCOUNTS, svc-NAME). Their tokens only "
            "read VL/EID/TB reports and dictionaries, never AD, patients, suggestions, events "
            "or admin operations. Legacy mode keeps local username/email login.\n"
            "- Eight usage/audit endpoints are available: POST /usage/events, "
            "six GET /usage reports and POST /admin/audit. Admin reports and "
            "audit require the verified Clerk admin=true claim in both modes. "
            "In enforced mode, /auth/users, /auth/create, /auth/update and "
            "/auth/delete return HTTP 410; user management belongs to Clerk.\n"
            "- User removal now deactivates the account, preserving its row and "
            "audit history. Repeated removal preserves the first timestamp. "
            "Inactive accounts cannot log in; previously issued API and Clerk "
            "JWTs are refused on the next protected data request after deactivation "
            "is committed. See docs/user-deactivation.md.\n"
            "- Reporting and dictionary errors use real HTTP status codes. "
            "5xx bodies contain only status, code and the generic message "
            "'An error occurred'. Failed reports are never served as HTTP 200 "
            "cache hits. See docs/reporting-errors-and-cache.md.\n"
            "- Reporting diagnostics use route patterns, HTTP codes and exception "
            "classes without patient details, query values or tracebacks. "
            "See docs/patient-log-privacy.md.\n\n"
            "Clerk permission changes require a renewed token; local deactivation "
            "takes effect on the next request. See CHANGELOG.md for release "
            "compatibility and deployment requirements."
        ),
        "version": API_VERSION,
    },
    "securityDefinitions": {
        "Bearer": {
            "type": "apiKey",
            "name": "Authorization",
            "in": "header",
            "description": "JWT Authorization header using the Bearer scheme. Example: 'Authorization: Bearer {token}'",
        }
    },
    "security": [{"Bearer": []}],
    "basePath": "/",
    "tags": [
        {
            "name": "HIV Viral Load/Laboratories",
            "description": "VL Laboratory-level analytics",
        },
        {
            "name": "HIV Viral Load/Facilities",
            "description": "VL Facility-level analytics",
        },
        {
            "name": "HIV Viral Load/Summary",
            "description": "VL Dashboard summary metrics",
        },
        {
            "name": "HIV Viral Load/Transport",
            "description": "VL sample transport TAT (collection to lab reception), weekly, from ReportData",
        },
        {
            "name": "HIV EID/Laboratories",
            "description": "EID Laboratory-level analytics",
        },
        {
            "name": "HIV EID/Facilities",
            "description": "EID Facility-level analytics",
        },
        {
            "name": "HIV EID/Summary",
            "description": "EID Dashboard summary metrics",
        },
        {
            "name": "HIV EID/Transport",
            "description": "EID sample transport TAT (collection to lab reception), weekly, from ReportData",
        },
        {
            "name": "Tuberculosis/Laboratories",
            "description": "TB Laboratory-level analytics",
        },
        {
            "name": "Tuberculosis/Facilities",
            "description": "TB Facility-level analytics",
        },
        {
            "name": "Tuberculosis/Summary",
            "description": "TB Dashboard summary metrics",
        },
        {
            "name": "Tuberculosis/Patients",
            "description": "TB Patient-level analytics",
        },
        {
            "name": "Authentication",
            "description": "Authentication endpoints",
        },
        {
            "name": "Clerk/Webhook",
            "description": "Clerk webhook endpoints",
        },
        {
            "name": "Dictionary/Facilities",
            "description": "Dictionary of facilities",
        },
        {
            "name": "Dictionary/Laboratories",
            "description": "Dictionary of laboratories",
        },
    ],
    "parameters": {
        "MonthsParameter": {
            "name": "month",
            "in": "query",
            "type": "array",
            "required": False,
            "items": {
                "type": "string",
                "enum": [
                    "January",
                    "February",
                    "March",
                    "April",
                    "May",
                    "June",
                    "July",
                    "August",
                    "September",
                    "October",
                    "November",
                    "December",
                ],
            },
        },
        "YearParameter": {
            "name": "year",
            "in": "query",
            "type": "array",
            "required": False,
            "items": {
                "type": "string",
                "enum": [
                    "2020",
                    "2021",
                    "2022",
                    "2023",
                    "2024",
                    "2025",
                ],
            },
        },
        "UserLoginParameters": {
            "name": "login",
            "in": "body",
            "schema": {"$ref": "#/definitions/user_login"},
            "required": True,
            "description": "Credentials for user authentication. Must be sent over HTTPS.",
        },
        "UserUpdateParameters": {
            "name": "update",
            "in": "body",
            "schema": {"$ref": "#/definitions/user_update"},
            "required": True,
            "description": "Requires a persisted Admin. Set a supported dashboard role; omit password and confirm_password together to retain the current password. Must be sent over HTTPS.",
        },
        "UserDeletionParameters": {
            "name": "delete",
            "in": "body",
            "schema": {"$ref": "#/definitions/user_deletion"},
            "required": True,
            "description": "Legacy mode: the user_id of the account to deactivate (active Admin only). Preserves the account and audit history; repeated removal does not change the first timestamp. With PERMISSIONS_ENFORCED=1 the operation returns HTTP 410.",
        },
        "UserCreateParameters": {
            "name": "create",
            "in": "body",
            "schema": {"$ref": "#/definitions/user_create"},
            "required": True,
            "description": "Requires a persisted Admin. Supported roles are Admin, global, vl, dpi, tb_gx, tb_cl, ad and unassigned user. Input is normalised case-insensitively. Must be sent over HTTPS.",
        },
        "ProvinceParameter": {
            "name": "province",
            "in": "query",
            "type": "array",
            "required": False,
            "items": {
                "type": "string",
                "enum": [
                    "Sofala",
                    "Manica",
                    "Cabo Delgado",
                    "Niassa",
                    "Maputo Provincia",
                    "Nampula",
                    "Gaza",
                    "Inhambane",
                    "Maputo Cidade",
                    "Tete",
                    "Zambezia",
                ],
            },
            "collectionFormat": "multi",
            "description": "The name(s) of the province(s) for which to retrieve all facilities. Multiple provinces can be selected.",
        },
        "DistrictParameter": {
            "name": "district",
            "in": "query",
            "type": "array",
            "required": False,
            "items": {
                "type": "string",
                "enum": [
                    "Muidumbe",
                    "Palma",
                    "Meluco",
                    "Namuno",
                    "Macomia",
                    "Mecufi",
                    "Pemba",
                    "Quissanga",
                    "Mueda",
                    "Ibo",
                    "Ancuabe",
                    "Chiure",
                    "Montepuez",
                    "Nangade",
                    "Metuge",
                    "Balama",
                    "Mocimboa da Praia",
                    "Chicualacuala",
                    "Chongoene",
                    "Bilene Macia",
                    "Mapai",
                    "Chigubo",
                    "Manjacaze",
                    "Mabalane",
                    "Limpopo",
                    "Chokwe",
                    "Chibuto",
                    "Xai-Xai",
                    "Massangena",
                    "Massingir",
                    "Guija",
                    "Vilankulo",
                    "Morrumbene",
                    "Jangamo",
                    "Homoine",
                    "Mabote",
                    "Maxixe",
                    "Panda",
                    "Govuro",
                    "Massinga",
                    "Inhambane",
                    "Inhassoro",
                    "Inharrime",
                    "Funhalouro",
                    "Zavala",
                    "Guro",
                    "Sussundenga",
                    "Manica",
                    "Mossurize",
                    "Vanduzi",
                    "Barue",
                    "Macossa",
                    "Chimoio",
                    "Machaze",
                    "Tambara",
                    "Gondola",
                    "Macate",
                    "Kamaxakeni",
                    "Katembe",
                    "Kamavota",
                    "Nlhamankulu",
                    "Kanyaka",
                    "KaMpfumu",
                    "KaMubukwana",
                    "Namaacha",
                    "Manhica",
                    "Boane",
                    "Moamba",
                    "Magude",
                    "Matola",
                    "Marracuene",
                    "Matutuine",
                    "Nacala Porto",
                    "Angoche",
                    "Nacala Velha",
                    "Mogincual",
                    "Cidade de Nampula",
                    "Muecate",
                    "Ribaue",
                    "Liupo",
                    "Monapo",
                    "Nacaroa",
                    "Larde",
                    "Mecuburi",
                    "Malema",
                    "Memba",
                    "Namapa-Erati",
                    "Moma",
                    "Mossuril",
                    "Murrupula",
                    "Lalaua",
                    "Mogovolas",
                    "Ilha de Mocambique",
                    "Meconta",
                    "Rapale",
                    "Lago",
                    "Mecanhelas",
                    "Majune",
                    "Muembe",
                    "Nipepe",
                    "Mecula",
                    "Ngauma",
                    "Chimbonila",
                    "Marrupa",
                    "Cidade de Lichinga",
                    "Cuamba",
                    "Metarica",
                    "Mavago",
                    "Maua",
                    "Sanga",
                    "Mandimba",
                    "Nhamatanda",
                    "Dondo",
                    "Chemba",
                    "Cheringoma",
                    "Buzi",
                    "Beira",
                    "Chibabava",
                    "Gorongoza",
                    "Muanza",
                    "Maringue",
                    "Marromeu",
                    "Machanga",
                    "Caia",
                    "Mutarara",
                    "Tsangano",
                    "Moatize",
                    "Zumbo",
                    "Angonia",
                    "Changara",
                    "Cahora Bassa",
                    "Maravia",
                    "Magoe",
                    "Tete",
                    "Doa",
                    "Chifunde",
                    "Macanga",
                    "Marara",
                    "Chiuta",
                    "Derre",
                    "Inhassunge",
                    "Lugela",
                    "Gurue",
                    "Alto Molocue",
                    "Maganja da Costa",
                    "Nicoadala",
                    "Morrumbala",
                    "Molumbo",
                    "Luabo",
                    "Gile",
                    "Mopeia",
                    "Pebane",
                    "Milange",
                    "Ile",
                    "Namarroi",
                    "Namacurra",
                    "Mocuba",
                    "Quelimane",
                    "Mulevala",
                    "Chinde",
                    "Mocubela",
                ],
            },
            "collectionFormat": "multi",
            "description": "The name(s) of the district(s) for which to retrieve all facilities. Multiple districts can be selected.",
        },
        "HealthFacilityParameter": {
            "name": "health_facility",
            "in": "query",
            "type": "str",
            "required": False,
            "example": "HG Machava",
            "description": "The name of the health facility to filter by (optional).",
        },
        "LabTypeParameter": {
            "name": "lab_type",
            "in": "query",
            "type": "string",
            "enum": ["conventional", "poc", "all"],
            "default": "all",
            "description": "Filter by test type (PCR conventional vs Point of Care)",
        },
        "TATCategoryParameter": {
            "name": "category",
            "in": "query",
            "type": "integer",
            "enum": [0, 1, 2, 3, 4, 5],
            "default": 0,
            "description": (
                "TAT segment (EID): 0=collection_hub_reception, 1=hub_reception_hub_registration, "
                "2=hub_registration_lab_reception, 3=lab_reception_lab_registration, "
                "4=lab_registration_analysis, 5=analysis_validation"
            ),
        },
        "ViewportParameter": {
            "name": "viewport",
            "in": "query",
            "type": "string",
            "description": "Map bounding box in CSV format: south,west,north,east",
        },
        "IntervalDates": {
            "name": "interval_dates",
            "in": "query",
            "type": "array",
            "required": False,
            "description": "The date range to filter by (optional).",
            "items": {"type": "string", "format": "date"},
            "example": ["2024-01-01", "2025-01-01"],
            "default": ["2024-01-01", "2025-01-01"],
        },
        "DisaggregationParameter": {
            "name": "disaggregation",
            "in": "query",
            "type": "string",
            "required": False,
            "description": "Group one level down (province -> district -> facility). Accepts true/True/1/yes (optional).",
            "enum": ["True", "False"],
        },
        "FacilityType": {
            "name": "facility_type",
            "in": "query",
            "type": "string",
            "required": False,
            "description": "The type of facility to filter by (optional).",
            "enum": ["province", "district", "health_facility"],
        },
        "GeneXpertResultType": {
            "name": "genexpert_result_type",
            "in": "query",
            "type": "string",
            "required": False,
            "description": "The type of result to filter by (GeneXpert or Xpert).",
            "enum": ["Ultra 6 Cores", "XDR 10 Cores"],
        },
        "TypeOfLaboratory": {
            "name": "type_of_laboratory",
            "in": "query",
            "type": "string",
            "required": False,
            "description": "The type of facility to filter by (optional).",
            "enum": ["Conventional", "Point_Of_Care", "All"],
        },
        "DrugTypeParameter": {
            "name": "drug",
            "in": "query",
            "type": "string",
            "required": True,
            "description": "The type of drug to filter by (optional).",
            "enum": [
                "Rifampicin",
                "Isoniazid",
                "Fluoroquinolona",
                "Kanamicin",
                "Capreomicin",
                "Amikacina",
                "Ethionamida",
            ],
        },
        "ConventionalLaboratories": {
            "name": "conventional_laboratories",
            "in": "query",
            "type": "array",
            "required": False,
            "description": "The name(s) of the conventional laboratories. Multiple conventional laboratories can be selected.",
            "items": {
                "type": "string",
                "enum": [
                    "PBT",
                    "PCA",
                    "PCH",
                    "PCM",
                    "PDM",
                    "PIC",
                    "PIT",
                    "PJC",
                    "PJT",
                    "PLC",
                    "PMA",
                    "PMT",
                    "PNC",
                    "PNT",
                    "PPC",
                    "PPG",
                    "PPI",
                    "PPM",
                    "PQA",
                    "PQC",
                    "PQM",
                    "PTB",
                    "PTC",
                    "PTT",
                    "PXA",
                ],
            },
            "collectionFormat": "multi",
            "example": ["PCA", "PCH", "PCM", "PDM", "PMT", "PMA"],
        },
        "PointOfCareLaboratories": {
            "name": "point_of_care_laboratories",
            "in": "query",
            "type": "array",
            "required": False,
            "description": "The name(s) of the point of care laboratories. Multiple point of care laboratories can be selected.",
            "items": {
                "type": "string",
                "enum": [
                    "CS Bagamoio",
                    "CS Mavalane",
                    "CS Munhava",
                    "HD Caia",
                    "CS Pebane-Sede",
                    "CS Mopeia-Sede",
                    "CS Mocuba",
                    "CS ILE-Sede",
                    "CS Nicoadala-Sede",
                    "HD Moma",
                    "CS Namialo",
                    "CS 25 De Setembro(Nampula)",
                    "CS Nametil",
                    "CS Natite",
                    "CS Namacurra-Sede",
                    "CS Maganja da Costa",
                    "HR Angoche",
                    "CS Muhala-Expansao",
                    "HR Montepuez",
                    "CS Malema",
                    "CS Mecuburi",
                    "CS Maquival Sede",
                    "CS Mocubela",
                    "CS Derre",
                    "CS Inhassunge-Sede",
                    "CS Lugela-Sede(Lugela)",
                    "CS Maxixe",
                    "HC Maputo",
                    "CS Machava II",
                    "CS Ponta Gea",
                    "CS Ancuabe",
                    "CS Namuno",
                    "CS Chongoene",
                    "CS Chissano",
                    "HR Alto Mulocue",
                    "HD Gurue",
                    "CS Milange",
                    "CS Morrumbala",
                    "HG Marrere",
                    "CS Alto Mae",
                    "CS Matola II",
                    "HD Nacala Porto",
                    "HD Mocuba",
                    "HD Milange",
                    "CS Guro-Sede",
                    "CS Macate",
                    "CS Metarica",
                    "CS Massangulo",
                    "CS Inhamizua",
                    "CS Militar de Matacuane",
                    "CS Molumbo",
                ],
            },
            "collectionFormat": "multi",
            "example": [],
        },
        "TestReasonParameter": {
            "name": "test_reason",
            "in": "query",
            "type": "array",
            "items": {
                "type": "string",
                "enum": [
                    "Routine",
                    "Repeat",
                    "Suspected treatment failure",
                    "Reason Not Specified",
                ],
            },
            "collectionFormat": "multi",
            "example": [],
        },
        "LabCodeParameter": {
            "name": "lab_code",
            "in": "query",
            "type": "array",
            "items": {"type": "string"},
            "collectionFormat": "multi",
            "required": False,
            "example": ["PCD", "PDD"],
            "description": "Laboratory code(s), e.g. PCD. Repeat the parameter or send a comma-separated list. "
            "Without lab_code or a location filter, tested_samples and the lab TAT endpoints default to "
            "conventional labs (codes starting with P).",
        },
        "AgeRangeParameter": {
            "name": "age_range",
            "in": "query",
            "type": "string",
            "required": False,
            "example": "15,49",
            "description": "Inclusive age range in years, as min,max (e.g. 15,49). No age filter is applied when omitted (the legacy API defaulted to 15,49; the dashboard sends 15,49 itself).",
        },
        "PregnantParameter": {
            "name": "pregnant",
            "in": "query",
            "type": "string",
            "enum": ["true", "false"],
            "required": False,
            "description": "Only pregnant women (Pregnant in YES/Yes/yes/Sim/SIM/sim).",
        },
        "BreastfeedingParameter": {
            "name": "breastfeeding",
            "in": "query",
            "type": "string",
            "enum": ["true", "false"],
            "required": False,
            "description": "Only breastfeeding women (BreastFeeding in YES/Yes/yes/Sim/SIM/sim).",
        },
        "DateBasisParameter": {
            "name": "date_basis",
            "in": "query",
            "type": "string",
            "enum": ["registration", "analysis"],
            "required": False,
            "description": "Which date the interval_dates window applies to. registration (default) = RegisteredDateTime; analysis = AnalysisDateTime (use for drill-downs from tested/suppression/pregnancy/age cards). rejected=true always uses the inclusive registration date, like the rejection cards.",
        },
        "TypeOfTestParameter": {
            "name": "type_of_test",
            "in": "query",
            "type": "string",
            "enum": ["Convencional", "Point-of-care"],
            "required": False,
            "description": "Only this type of test (TypeOfTest in ReportData's transport tables).",
        },
        "TransportFacilityType": {
            "name": "facility_type",
            "in": "query",
            "type": "string",
            "enum": ["province", "district", "health_facility"],
            "required": False,
            "description": "Level of the rows: one per province (default), district or requesting health facility.",
        },
        "RejectedParameter": {
            "name": "rejected",
            "in": "query",
            "type": "string",
            "enum": ["true", "false"],
            "required": False,
            "description": "Only rejected samples (LIMSRejectionCode or HIVVL_LIMSRejectionCode non-empty).",
        },
    },
    "definitions": {
        "Facilities": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "FacilityName": {"type": "string"},
                    "FacilityCode": {"type": "string"},
                    "FacilityType": {"type": "string"},
                    "FacilityNationalCode": {"type": "string"},
                    "ProvinceName": {"type": "string"},
                    "DistrictName": {"type": "string"},
                    "HFStatus": {"type": "integer"},
                    "Latitude": {"type": "string"},
                    "Longitude": {"type": "string"},
                },
            },
            "description": "A list of facilities with their details.",
        },
        "user_login": {
            "type": "object",
            "required": ["password"],
            "description": "Legacy mode: provide username or email and the local password; both identifiers must match the same unique account and ambiguous identifiers return HTTP 401. With PERMISSIONS_ENFORCED=1, only configured service usernames (API_SERVICE_ACCOUNTS) with their secret can log in. Human users use Clerk session tokens. Inactive accounts receive the same generic HTTP 401 as invalid credentials.",
            "properties": {
                "username": {
                    "type": "string",
                    "minLength": 3,
                    "maxLength": 50,
                    "example": "johndoe",
                    "description": "Local username. Required when email is omitted.",
                },
                "email": {
                    "type": "string",
                    "format": "email",
                    "example": "johndoe@example.com",
                    "description": "Local email. Required when username is omitted; when used alone, must identify a unique account.",
                },
                "password": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 72,
                    "format": "password",
                    "example": "password123",
                    "description": "Existing local password, at most 72 UTF-8 bytes. The public user_id is not a password. Must be sent over HTTPS.",
                },
            },
        },
        "user_update": {
            "type": "object",
            "required": [
                "user_id",
                "username",
                "first_name",
                "last_name",
                "email",
                "role",
            ],
            "properties": {
                "user_id": {
                    "type": "string",
                    "minLength": 6,
                    "maxLength": 100,
                    "example": "1234567890",
                    "description": "The ID of the user to update.",
                },
                "username": {
                    "type": "string",
                    "minLength": 3,
                    "maxLength": 50,
                    "example": "johndoe",
                    "description": "The new username of the user.",
                },
                "password": {
                    "type": "string",
                    "minLength": 6,
                    "maxLength": 100,
                    "format": "password",
                    "example": "newpassword123",
                    "description": "The new password of the user. Optional. Must be sent over HTTPS.",
                },
                "confirm_password": {
                    "type": "string",
                    "minLength": 6,
                    "maxLength": 100,
                    "format": "password",
                    "example": "newpassword123",
                    "description": "The confirmation of the new password. Optional. Must match the password field if provided.",
                },
                "role": {
                    "type": "string",
                    "enum": list(CANONICAL_ROLES),
                    "example": "user",
                    "description": "Role to assign: Admin, global, vl, dpi, tb_gx, tb_cl, ad or unassigned user. Normalised case-insensitively.",
                },
                "email": {
                    "type": "string",
                    "format": "email",
                    "example": "johndoe@example.com",
                    "description": "The email address of the user.",
                },
                "first_name": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 50,
                    "example": "John",
                    "description": "The first name of the user.",
                },
                "last_name": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 50,
                    "example": "Doe",
                    "description": "The last name of the user.",
                },
            },
        },
        "user_create": {
            "type": "object",
            "required": [
                "username",
                "first_name",
                "last_name",
                "password",
                "confirm_password",
                "email",
                "role",
            ],
            "properties": {
                "username": {
                    "type": "string",
                    "minLength": 3,
                    "maxLength": 50,
                    "example": "johndoe",
                    "description": "The new username of the user.",
                },
                "password": {
                    "type": "string",
                    "minLength": 6,
                    "maxLength": 100,
                    "format": "password",
                    "example": "newpassword123",
                    "description": "The new password of the user. Required. Must be sent over HTTPS.",
                },
                "confirm_password": {
                    "type": "string",
                    "minLength": 6,
                    "maxLength": 100,
                    "format": "password",
                    "example": "newpassword123",
                    "description": "The required password confirmation. Must match the password field.",
                },
                "role": {
                    "type": "string",
                    "enum": list(CANONICAL_ROLES),
                    "example": "user",
                    "description": "New dashboard role, normalised case-insensitively. Only a persisted Admin may assign it; user has no reporting scope.",
                },
                "email": {
                    "type": "string",
                    "format": "email",
                    "example": "johndoe@example.com",
                    "description": "The email address of the user.",
                },
                "first_name": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 50,
                    "example": "John",
                    "description": "The first name of the user.",
                },
                "last_name": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 50,
                    "example": "Doe",
                    "description": "The last name of the user.",
                },
            },
        },
        "user_deletion": {
            "type": "object",
            "required": ["user_id"],
            "description": "Active Admin only. Logically deactivate the account, preserving its row and audit history. Repeated requests keep the first updated_at and do not add another transition audit. Existing JWTs are refused on the next protected request.",
            "properties": {
                "user_id": {
                    "type": "string",
                    "minLength": 6,
                    "maxLength": 50,
                    "example": "1234567890",
                    "description": "The user_id (NVARCHAR(50)) of the account to deactivate.",
                },
            },
        },
    },
}


_BASE_SWAGGER_TEMPLATE["parameters"].update(AD_PARAMETERS)
_BASE_SWAGGER_TEMPLATE["definitions"].update(AD_DEFINITIONS)
_BASE_SWAGGER_TEMPLATE["definitions"].update(VL_DIMENSION_DEFINITIONS)
_BASE_SWAGGER_TEMPLATE["tags"].append({"name": "HIV Advanced Disease/CD4", "description": "CD4 geographic aggregates and authorized patient drill-down."})
for _section in ("Summary", "Facilities", "Laboratory"):
    _BASE_SWAGGER_TEMPLATE["tags"].append({"name": "HIV Advanced Disease/CD4 " + _section, "description": "CD4 " + _section.lower() + " reports with fixed internal dates."})


def _current_git_branch(project_root=None):
    """Read this checkout's HEAD, including linked worktrees, without running Git.

    Detached/missing/unreadable metadata has no deployment meaning. Never inspect
    unrelated ancestor repositories or use request headers to select a profile.
    """
    root = Path(project_root) if project_root is not None else Path(__file__).resolve().parents[1]
    try:
        git_dir = root / ".git"
        if git_dir.is_file():
            marker = git_dir.read_text(encoding="utf-8").strip()
            if not marker.startswith("gitdir:") or not marker[7:].strip():
                return None
            git_dir = Path(marker[7:].strip())
            if not git_dir.is_absolute():
                git_dir = root / git_dir
        head = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return None
    prefix = "ref: refs/heads/"
    return head[len(prefix):] if head.startswith(prefix) else None


def build_swagger_template(environ=None):
    """Select branch/profile defaults, then apply explicit documentation settings.

    OPENLDR_ENV overrides branch detection; unknown/detached checkouts use izi.
    Empty overrides preserve the selected profile's values. Hosts contain
    a hostname and optional port, without a URL scheme, path or credentials.
    Validation errors identify the setting without echoing its contents.
    """
    settings = os.environ if environ is None else environ
    requested_profile = settings.get("OPENLDR_ENV", "").strip().lower()
    if requested_profile:
        profile = _PROFILE_NAMES.get(requested_profile)
        if profile is None:
            raise ValueError("Invalid OPENLDR_ENV: expected izi, dev or prod")
    else:
        profile = _BRANCH_PROFILES.get(_current_git_branch(), "izi")
    default_host, default_schemes = _SWAGGER_PROFILES[profile]
    template = deepcopy(_BASE_SWAGGER_TEMPLATE)
    template["host"] = default_host
    template["schemes"] = list(default_schemes)
    host = settings.get("SWAGGER_HOST", "").strip()
    if host:
        try:
            parsed = urlsplit("//" + host)
            valid = (
                parsed.hostname and parsed.username is None and parsed.password is None
                and parsed.netloc == host
                and re.fullmatch(r"[A-Za-z0-9.:-]+", parsed.hostname)
                and not parsed.path and not parsed.query and not parsed.fragment
                and not any(character.isspace() for character in host)
                and not host.endswith(":")
                and (parsed.port is None or 1 <= parsed.port <= 65535)
            )
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("Invalid SWAGGER_HOST: expected hostname and optional port")
        template["host"] = host
    raw_schemes = settings.get("SWAGGER_SCHEMES", "").strip()
    if raw_schemes:
        schemes = [value.strip().lower() for value in raw_schemes.split(",")]
        if any(value not in {"http", "https"} for value in schemes) or len(set(schemes)) != len(schemes):
            raise ValueError("Invalid SWAGGER_SCHEMES: expected http and/or https")
        template["schemes"] = schemes
    return template


# Compatibility for existing imports. The running app calls the builder again
# with its process environment; this exported snapshot only selects Git defaults.
swagger_template = build_swagger_template({})
