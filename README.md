# OpenLDR API

A RESTful API for epidemiological and laboratory reporting, with endpoints for Tuberculosis (TB) GeneXpert, HIV Viral Load (VL), HIV EID, advanced HIV disease CD4 aggregates, dictionary data, and user authentication.

**Current code version: 5.0.0.**
CD4 [rejection reasons](docs/cd4-rejection-groups.md) now return one row per
location and family in laboratories/facilities. `rejection_code`/`rejection_reason`
are representative family values; use the new `rejection_group` key and
`source_reasons` for original pairs/counts. This is a breaking change limited
to these two reports; dates, parameters and permissions stay the same.
The [public contract](docs/api-contract.md), [release checklist](docs/release-checklist.md)
and [AD/EPTS integration guide](docs/module-integration.md) consolidate the
current API and the requirements for the next domains. New modules share one
route registry and can run `python -m tools.check_api_contract` before merging.
Swagger now selects the host/scheme order from the checkout branch at startup;
see the [environment contract](docs/api-contract.md). The dedicated
[AD implementation plan](docs/ad-implementation-plan.md) now includes the
received indicators, [candidate SQL](sql/ad/README.md) and an
[endpoint proposal](docs/ad-endpoint-plan.md) for models, services and controllers.
AD access is prepared in both modes; Clerk requires an explicit `ad` grant and
services retain VL/EID/TB only. Usage events/reports accept `ad`.
VL adds [six grouped-test reports](docs/vl-test-dimensions.md): specimen type
and equipment in summary, facilities and laboratories. AnalysisDateTime is
internal; mappings are shared, SAT uses its description, and other/unknown/
inconsistent records stay visible. Those additive 4.1.0 reports remain unchanged.
The [CD4 endpoints](docs/cd4-api.md) provide summary, facility and laboratory reports
for registered, tested, validated and rejected records, monthly series, sex/age,
specimen types, CD4 ranges, TAT and map data. Requests contain only the date
interval and relevant location/lab filters; each service owns its date rule.
Blank province means all source provinces, including locations with no events.
Patient searches have separate registration/analysis/validation routes;
TB-LAM, CrAg and clinical EPTS routes remain pending.
Stage 4 passed all 25 native SQL Server 2014 integration cases on 1 December
2026; see the [SQL validation runbook](docs/sqlserver-validation.md). Personal
API acceptance and production deployment remain separate steps.
The release number and highlights are displayed in
Swagger at `/apidocs/` and in `info.version` at `/apispec_1.json`. See the
[changelog](CHANGELOG.md) for changes and compatibility notes. Production rollout
requires SQL Server migration validation and application of the
[user deactivation migration](sql/auth/001_add_user_is_active.sql) before deploying
the new API version; see the [deployment guide](docs/user-deactivation.md).

## Table of Contents

- [Overview](#overview)
- [Project Structure](#project-structure)
- [Tech Stack](#tech-stack)
- [API Documentation](#api-documentation)
  - [Active Route Modules](#active-route-modules)
  - [Authentication Endpoints](#authentication-endpoints)
  - [Tuberculosis GeneXpert Endpoints](#tuberculosis-genexpert-endpoints)
  - [HIV Viral Load Endpoints](#hiv-viral-load-endpoints)
  - [HIV EID Endpoints](#hiv-eid-endpoints)
  - [Dictionary Endpoints](#dictionary-endpoints)
- [Release history and versioning](CHANGELOG.md)
- [Common Parameters](#common-parameters)
- [Pagination](#pagination)
- [Authentication](#authentication)
- [Dashboard roles and access matrix](docs/access-control.md)
- [Clerk permission rollout and account operations](docs/permissions-rollout.md)
- [Doubts and suggestions](docs/suggestions.md)
- [Getting Started](#getting-started)
- [Deployment](#deployment)
- [Environment Setup](#environment-setup)
- [Testing](#testing)
- [SQL Server 2014 integration and migration validation](docs/sqlserver-validation.md)
- [Priority improvement stages](docs/priority-improvements.md)
- [Public API contract](docs/api-contract.md)
- [Integration and release checklist](docs/release-checklist.md)
- [Next modules: AD and EPTS](docs/module-integration.md)
- [AD implementation plan](docs/ad-implementation-plan.md)
- [Troubleshooting](#troubleshooting)
- [Error Handling](#error-handling)

## Overview

The OpenLDR API provides REST endpoints for analytics and reporting across Tuberculosis GeneXpert (TB GX), HIV Viral Load (VL), HIV EID, dictionary/reference data, and authentication. The API includes JWT-based authentication, Clerk webhook integration, Swagger documentation via Flasgger, and patient endpoints with pagination.

## Project Structure

```
OpenLDR_API/
├── app.py                     # Entry point / route registration
├── requirements.txt           # Python dependencies
├── Dockerfile                 # Container image
├── docker-compose.yml         # Local container orchestration
├── auth/                      # JWT + Clerk authentication module
├── tb/gxpert/                 # TB GeneXpert endpoints/controllers/services/models
├── hiv/vl/                    # HIV Viral Load endpoints/controllers/services/models
├── hiv/eid/                   # HIV EID endpoints/controllers/services/models
├── dict/                      # Dictionary/reference data endpoints
├── db/database.py             # SQLAlchemy instance
├── utilities/                 # Shared utilities + Swagger template
├── configs/
│   ├── paths.py               # Config loader + SQLAlchemy binds
│   ├── configs.ini            # Windows/local config source (gitignored)
│   └── configs.zip            # Backup config archive
├── tests/                     # Pytest and integration tests
└── docs/                      # Additional docs
```

## Tech Stack

### Core Framework
- **Flask 3.1.0** - Web framework
- **Flask-RESTful 0.3.10** - REST API extensions
- **Flask-SQLAlchemy 3.1.1** - Database ORM
- **SQLAlchemy 2.0.40** - Core database toolkit

### Authentication & Security
- **Flask-JWT-Extended 4.7.1** - JWT authentication
- **bcrypt 4.3.0** - Password hashing
- **PyJWT 2.10.1** - JWT handling
- **cryptography 45.0.6** - Cryptographic operations

### Database & Data Processing
- **pyodbc 5.2.0** - SQL Server database driver
- **pandas 2.2.3** - Data manipulation
- **numpy 2.2.4** - Numerical computing
- **openpyxl 3.1.5** - Excel file handling

### API Documentation & CORS
- **flasgger 0.9.7.1** - Swagger UI documentation
- **Flask-CORS 5.0.1** - Cross-origin resource sharing

### External Integrations
- **requests 2.32.3** - HTTP client
- **httpx 0.28.1** - Async HTTP client
- **google-generativeai 0.3.2** - Google AI integration
- **deep-translator 1.11.4** - Translation services

### Production & Deployment
- **gunicorn 23.0.0** - WSGI HTTP server
- **waitress 3.0.2** - WSGI server
- **Docker** - Containerization

### Development & Utilities
- **python-dateutil 2.9.0** - Date/time utilities
- **PyYAML 6.0.2** - YAML parsing
- **beautifulsoup4 4.13.3** - HTML/XML parsing
- **tqdm 4.67.1** - Progress bars

## API Documentation

### Active Route Modules

The application and tests register the following modules through the shared
[route registry](utilities/route_registry.py). AD publishes 42 CD4 GETs across summary, facilities, laboratories
and protected patient populations; the remaining AD/EPTS routes follow the
[integration guide](docs/module-integration.md).

| Module | Prefix | Route file |
|--------|--------|------------|
| Authentication | `/auth/*` | `auth/routes.py` |
| Dictionary | `/dict/*` | `dict/routes.py` |
| TB GeneXpert | `/tb/gx/*` | `tb/gxpert/routes.py` |
| TB Cultura | `/tb/cultura/*` | `tb/cultura/routes.py` |
| HIV Viral Load | `/hiv/vl/*` | `hiv/vl/routes.py` |
| HIV EID | `/hiv/eid/*` | `hiv/eid/routes.py` |
| HIV Advanced Disease / CD4 | `/hiv/ad/cd4/summary/*` | [AD routes](hiv/ad/routes.py) |
| Usage and administrative audit | `/usage/*`, `/admin/audit` | `usage/routes.py` |
| Doubts and suggestions | `/tb`, `/tb/gx`, `/tb/cultura`, `/hiv`, `/hiv/vl`, `/hiv/eid` + `/send-suggestion` | `suggestions/routes.py` |

See [Doubts and suggestions](docs/suggestions.md) for the payload, authentication and SMTP configuration.

### Authentication Endpoints

| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|---------------|
| `POST` | `/auth/login` | Login with username or email and local password, returns JWT token | No |
| `POST` | `/auth/create` | Create a new user (Admin only) | Yes (JWT) |
| `PUT` | `/auth/update` | Update user details (Admin only) | Yes (JWT) |
| `DELETE` | `/auth/delete` | Logically deactivate a user (active Admin only) | Yes (JWT) |
| `GET` | `/auth/users` | List active users (active Admin only) | Yes (JWT) |
| `POST` | `/auth/clerk` | Clerk webhook handler for external auth events | No (Webhook) |

With `PERMISSIONS_ENFORCED=1`, `/auth/users`, `/auth/create`, `/auth/update` and
`/auth/delete` return **410** before authentication; user management belongs to
Clerk. Local `/auth/login` then accepts only configured service usernames and
their secrets. Human users use Clerk session tokens. With enforcement off,
the legacy account-management and local-login contracts remain available.

#### Clerk Webhook Events

The `/auth/clerk` endpoint handles the following Clerk events:

- **`session.created`** — Logs in an existing user or auto-creates a new one
- **`session.removed`** / **`session.ended`** — Logs out the user
- **`user.created`** — Creates a new user from Clerk data
- **`user.updated`** — Updates user info from Clerk data
- **`user.deleted`** — Logically deactivates the local user, preserving history

### Usage and administrative audit

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/usage/events` | Record the authenticated user's page view |
| GET | `/usage/summary/` | Active users and sessions, with the previous period |
| GET | `/usage/active_users_by_month/` | Monthly active users by dashboard |
| GET | `/usage/by_dashboard/` | Users and sessions by dashboard |
| GET | `/usage/top_users/` | Users with most sessions |
| GET | `/usage/top_pages/` | Most viewed pages |
| GET | `/usage/patient_access/` | Counts of patient-row accesses |
| POST | `/admin/audit` | Record an administrative action |

The six GET reports and administrative audit require the verified Clerk
`openldr.admin=true` claim in both modes; a local Admin role alone does not
grant this access. GET reports require `interval_dates=start,end` with both
dates included, in UTC, within `1753-01-01` and `9999-12-30`. The maximum is
366 inclusive days by default, configurable with `USAGE_REPORT_MAX_DAYS` or
`[Usage] report_max_days`; summary also requires its previous period to fit.
Invalid/repeated filters return 400. Only rankings accept `limit` (1–100);
monthly and per-dashboard grouped reports do not accept a dashboard filter.
See the [usage report contract and validation guide](docs/usage-reports.md).
In enforced mode, page views also require the body's dashboard
and service accounts cannot write events. Tables must be provisioned using the
[manual SQL script](tools/sql/2026-11-05-usage-tables.sql). See the
[access matrices](docs/access-control.md) for the complete policy.

### Tuberculosis GeneXpert Endpoints

#### Facilities Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/tb/gx/facilities/registered_samples/` | Total samples registered by facility |
| `GET` | `/tb/gx/facilities/registered_samples_by_month/` | Registered samples by facility by month |
| `GET` | `/tb/gx/facilities/tested_samples/` | Total samples tested by facility |
| `GET` | `/tb/gx/facilities/tested_samples_by_month/` | Tested samples by facility by month |
| `GET` | `/tb/gx/facilities/tested_samples_disaggregated/` | Tested samples disaggregated by facility |
| `GET` | `/tb/gx/facilities/tested_samples_disaggregated_by_gender/` | Tested samples disaggregated by gender |
| `GET` | `/tb/gx/facilities/tested_samples_disaggregated_by_age/` | Tested samples disaggregated by age |
| `GET` | `/tb/gx/facilities/tested_samples_by_sample_types/` | Tested samples by sample types |
| `GET` | `/tb/gx/facilities/tested_samples_types_disaggregated_by_age/` | Sample types disaggregated by age |
| `GET` | `/tb/gx/facilities/tested_samples_disaggregated_by_drug_type/` | Tested samples by drug type |
| `GET` | `/tb/gx/facilities/tested_samples_disaggregated_by_drug_type_by_age/` | Tested samples by drug type and age |
| `GET` | `/tb/gx/facilities/rejected_samples/` | Rejected samples by facility |
| `GET` | `/tb/gx/facilities/rejected_samples_by_month/` | Rejected samples by facility by month |
| `GET` | `/tb/gx/facilities/rejected_samples_by_reason/` | Rejected samples by reason |
| `GET` | `/tb/gx/facilities/rejected_samples_by_reason_by_month/` | Rejected samples by reason by month |
| `GET` | `/tb/gx/facilities/trl_samples_by_days/` | Turnaround time in days |
| `GET` | `/tb/gx/facilities/trl_samples_by_days_by_month/` | Turnaround time in days by month |
| `GET` | `/tb/gx/facilities/trl_samples_avg_by_days/` | Average turnaround time in days |
| `GET` | `/tb/gx/facilities/trl_samples_avg_by_days_by_month/` | Average turnaround time by month |
| `GET` | `/tb/gx/facilities/trl_samples_by_days_tb/` | Turnaround time in days (TB-specific) |

#### Laboratory Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/tb/gx/laboratories/registered_samples/` | Registered samples by laboratory |
| `GET` | `/tb/gx/laboratories/tested_samples/` | Tested samples by laboratory |
| `GET` | `/tb/gx/laboratories/registered_samples_by_month/` | Registered samples by lab by month |
| `GET` | `/tb/gx/laboratories/tested_samples_by_month/` | Tested samples by lab by month |
| `GET` | `/tb/gx/laboratories/tested_samples_by_sample_types/` | Tested samples by sample types |
| `GET` | `/tb/gx/laboratories/tested_samples_by_sample_types_by_month/` | Sample types by month |
| `GET` | `/tb/gx/laboratories/rejected_samples/` | Rejected samples by laboratory |
| `GET` | `/tb/gx/laboratories/rejected_samples_by_month/` | Rejected samples by lab by month |
| `GET` | `/tb/gx/laboratories/rejected_samples_by_reason/` | Rejected samples by reason |
| `GET` | `/tb/gx/laboratories/rejected_samples_by_reason_by_month/` | Rejected by reason by month |
| `GET` | `/tb/gx/laboratories/tested_samples_by_drug_type/` | Tested samples by drug type |
| `GET` | `/tb/gx/laboratories/tested_samples_by_drug_type_by_month/` | Drug type by month |
| `GET` | `/tb/gx/laboratories/trl_samples_by_lab_in_days/` | Turnaround time in days |
| `GET` | `/tb/gx/laboratories/trl_samples_by_lab_in_days_by_month/` | Turnaround time by month |
| `GET` | `/tb/gx/laboratories/trl_samples_avg_by_days/` | Average turnaround time in days |
| `GET` | `/tb/gx/laboratories/trl_samples_avg_by_days_by_month/` | Average turnaround time by month |

#### Summary Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/tb/gx/summary/summary_header_component/` | Dashboard header component summary |
| `GET` | `/tb/gx/summary/positivity_by_month/` | Positivity rate by month |
| `GET` | `/tb/gx/summary/positivity_by_lab/` | Positivity rate by laboratory |
| `GET` | `/tb/gx/summary/positivity_by_lab_by_age/` | Positivity rate by lab by age |
| `GET` | `/tb/gx/summary/sample_types_by_month/` | Sample types by month by age |
| `GET` | `/tb/gx/summary/sample_types_by_facility_by_age/` | Sample types by facility by age |

#### Patient Endpoints

All patient endpoints require **Admin** role and support **pagination**.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/tb/gx/patients/by_name/` | Search patients by first name or surname (partial match) |
| `GET` | `/tb/gx/patients/by_facility/` | Get patients registered at a specific health facility |
| `GET` | `/tb/gx/patients/by_sample_type/` | Get patients filtered by sample type (`sputum`, `feces`, `urine`, `blood`) |
| `GET` | `/tb/gx/patients/by_result_type/` | Get patients filtered by result type (`detected`, `not_detected`, `indeterminate`, `error`, `invalid`) |

### HIV Viral Load Endpoints

#### Laboratory Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/hiv/vl/laboratories/registered_samples/` | Registered VL samples by laboratory |
| `GET` | `/hiv/vl/laboratories/registered_samples_by_month/` | Registered VL samples by month |
| `GET` | `/hiv/vl/laboratories/tested_samples/` | Tested VL samples by laboratory |
| `GET` | `/hiv/vl/laboratories/tested_samples_by_month/` | Tested VL samples by month |
| `GET` | `/hiv/vl/laboratories/tested_samples_by_gender/` | Tested VL samples by gender |
| `GET` | `/hiv/vl/laboratories/tested_samples_by_gender_by_lab/` | Tested VL samples by gender and laboratory |
| `GET` | `/hiv/vl/laboratories/tested_samples_by_age/` | Tested VL samples by age |
| `GET` | `/hiv/vl/laboratories/tested_samples_by_test_reason/` | Tested VL samples by test reason |
| `GET` | `/hiv/vl/laboratories/tested_samples_pregnant/` | Tested VL samples for pregnant clients |
| `GET` | `/hiv/vl/laboratories/tested_samples_breastfeeding/` | Tested VL samples for breastfeeding clients |
| `GET` | `/hiv/vl/laboratories/rejected_samples/` | Rejected VL samples by laboratory |
| `GET` | `/hiv/vl/laboratories/rejected_samples_by_month/` | Rejected VL samples by month |
| `GET` | `/hiv/vl/laboratories/tat_by_lab/` | Turnaround time by laboratory |
| `GET` | `/hiv/vl/laboratories/tat_by_month/` | Turnaround time by month |
| `GET` | `/hiv/vl/laboratories/suppression/` | Viral suppression indicators |

#### Facility Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/hiv/vl/facilities/registered_samples/` | Registered VL samples by facility |
| `GET` | `/hiv/vl/facilities/tested_samples_by_month/` | Tested VL samples by month |
| `GET` | `/hiv/vl/facilities/tested_samples_by_facility/` | Tested VL samples by facility |
| `GET` | `/hiv/vl/facilities/tested_samples_by_gender_by_month/` | Tested VL samples by gender and month |
| `GET` | `/hiv/vl/facilities/tested_samples_by_gender_by_facility/` | Tested VL samples by gender and facility |
| `GET` | `/hiv/vl/facilities/tested_samples_by_age_by_month/` | Tested VL samples by age and month |
| `GET` | `/hiv/vl/facilities/tested_samples_by_age_by_facility/` | Tested VL samples by age and facility |
| `GET` | `/hiv/vl/facilities/tested_samples_by_test_reason_by_month/` | Tested VL samples by test reason and month |
| `GET` | `/hiv/vl/facilities/tested_samples_by_test_reason_by_facility/` | Tested VL samples by test reason and facility |
| `GET` | `/hiv/vl/facilities/tested_samples_pregnant/` | Tested VL samples for pregnant clients |
| `GET` | `/hiv/vl/facilities/tested_samples_breastfeeding/` | Tested VL samples for breastfeeding clients |
| `GET` | `/hiv/vl/facilities/rejected_samples_by_month/` | Rejected VL samples by month |
| `GET` | `/hiv/vl/facilities/rejected_samples_by_facility/` | Rejected VL samples by facility |
| `GET` | `/hiv/vl/facilities/tat_by_month/` | Facility turnaround time by month |
| `GET` | `/hiv/vl/facilities/tat_by_facility/` | Facility turnaround time by facility |

#### Summary Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/hiv/vl/summary/header_indicators_by_month/` | Header indicators by month |
| `GET` | `/hiv/vl/summary/number_of_samples_by_month/` | Number of VL samples by month |
| `GET` | `/hiv/vl/summary/viral_suppression_by_month/` | Viral suppression by month |
| `GET` | `/hiv/vl/summary/tat_by_month/` | Turnaround time by month |
| `GET` | `/hiv/vl/summary/suppression_by_province_by_month/` | Viral suppression by province and month |
| `GET` | `/hiv/vl/summary/samples_history/` | Historical VL sample trend |

#### Patient Endpoints

All patient endpoints require **Admin** role and support **pagination**.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/hiv/vl/patients/by_name/` | Search VL patients by first name/surname |
| `GET` | `/hiv/vl/patients/by_facility/` | VL patients by health facility |
| `GET` | `/hiv/vl/patients/by_result_type/` | VL patients by result category |
| `GET` | `/hiv/vl/patients/by_test_reason/` | VL patients by test reason |

### HIV EID Endpoints

#### Laboratory Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/hiv/eid/laboratories/tested_samples_by_month/` | Tested EID samples by month |
| `GET` | `/hiv/eid/laboratories/registered_samples_by_month/` | Registered EID samples by month |
| `GET` | `/hiv/eid/laboratories/tested_samples/` | Tested EID samples |
| `GET` | `/hiv/eid/laboratories/tat/` | EID turnaround time summary |
| `GET` | `/hiv/eid/laboratories/tat_samples/` | EID turnaround time sample counts |
| `GET` | `/hiv/eid/laboratories/rejected_samples/` | Rejected EID samples |
| `GET` | `/hiv/eid/laboratories/rejected_samples_by_month/` | Rejected EID samples by month |
| `GET` | `/hiv/eid/laboratories/samples_by_equipment/` | EID samples by equipment |
| `GET` | `/hiv/eid/laboratories/samples_by_equipment_by_month/` | EID samples by equipment and month |
| `GET` | `/hiv/eid/laboratories/sample_routes/` | EID sample transport routes |
| `GET` | `/hiv/eid/laboratories/sample_routes_viewport/` | EID route viewport data |

#### Facility Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/hiv/eid/facilities/registered_samples/` | Registered EID samples by facility |
| `GET` | `/hiv/eid/facilities/registered_samples_by_month/` | Registered EID samples by month |
| `GET` | `/hiv/eid/facilities/tested_samples/` | Tested EID samples by facility |
| `GET` | `/hiv/eid/facilities/tested_samples_by_month/` | Tested EID samples by month |
| `GET` | `/hiv/eid/facilities/tested_samples_by_gender/` | Tested EID samples by gender |
| `GET` | `/hiv/eid/facilities/tested_samples_by_gender_by_month/` | Tested EID samples by gender and month |
| `GET` | `/hiv/eid/facilities/tat_avg_by_month/` | Average TAT by month |
| `GET` | `/hiv/eid/facilities/tat_avg/` | Average TAT by facility grouping |
| `GET` | `/hiv/eid/facilities/tat_days_by_month/` | TAT in days by month |
| `GET` | `/hiv/eid/facilities/tat_days/` | TAT in days by facility grouping |
| `GET` | `/hiv/eid/facilities/rejected_samples_by_month/` | Rejected EID samples by month |
| `GET` | `/hiv/eid/facilities/rejected_samples/` | Rejected EID samples by facility |
| `GET` | `/hiv/eid/facilities/key_indicators/` | Facility key indicators |
| `GET` | `/hiv/eid/facilities/tested_samples_by_age/` | Tested EID samples by age |

#### Summary Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/hiv/eid/summary/indicators/` | EID dashboard indicators |
| `GET` | `/hiv/eid/summary/tat/` | EID summary turnaround time |
| `GET` | `/hiv/eid/summary/tat_samples/` | EID summary TAT sample counts |
| `GET` | `/hiv/eid/summary/positivity/` | EID positivity summary |
| `GET` | `/hiv/eid/summary/number_of_samples/` | EID number of samples |
| `GET` | `/hiv/eid/summary/indicators_by_province/` | EID indicators by province |
| `GET` | `/hiv/eid/summary/samples_positivity/` | EID sample positivity trend |
| `GET` | `/hiv/eid/summary/rejected_samples_by_month/` | Rejected EID samples by month |
| `GET` | `/hiv/eid/summary/samples_by_equipment/` | EID samples by equipment |
| `GET` | `/hiv/eid/summary/samples_by_equipment_by_month/` | EID samples by equipment and month |

### Dictionary Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/dict/laboratories/` | Get all laboratories |
| `GET` | `/dict/laboratories/provinces/` | Get laboratories by province |
| `GET` | `/dict/laboratories/province/districts/` | Get laboratories by district |
| `GET` | `/dict/facilities/` | Get all facilities |
| `GET` | `/dict/facilities/provinces/` | Get facilities by province |
| `GET` | `/dict/facilities/province/districts/` | Get facilities by district |

## Common Parameters

The API accepts several common parameters across endpoints:

### Query Parameters

The table below covers the existing domains. CD4 uses only `interval_dates`,
`province`, `district`, `health_facility`, and `lab_code` on laboratory reports;
date columns and geographic drill-down are internal service rules. See the
[CD4 contract](docs/cd4-api.md) for its smaller request contract.

| Parameter | Type | Description |
|-----------|------|-------------|
| `interval_dates` | string | Date range filter as `YYYY-MM-DD,YYYY-MM-DD` |
| `province` | string[] | Filter by province name (supports multiple values) |
| `district` | string[] | Filter by district name (supports multiple values) |
| `health_facility` | string | Filter by health facility name |
| `facility_type` | string | Type of facility (`province`, `district`, `health_facility`) |
| `gene_xpert_result_type` | string | GeneXpert result type filter |
| `type_of_laboratory` | string | Laboratory type |
| `laboratory` | string | Filter by laboratory name |
| `disaggregation` | string | Whether to include disaggregated data (`True`/`False`) |

### Patient-Specific Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `first_name` | string | Patient first name (partial match) |
| `surname` | string | Patient surname (partial match) |
| `sample_type` | string | Specimen type: `sputum`, `feces`, `urine`, `blood` |
| `result_type` | string | Result category: `detected`, `not_detected`, `indeterminate`, `error`, `invalid` |
| `test_reason` | string | VL patient test reason filter |

## Pagination

Patient endpoints support server-side pagination to handle large datasets efficiently. Pagination is applied at the SQL query level using `OFFSET`/`LIMIT` for optimal performance.

### Pagination Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `page` | integer | `1` | Page number (1-indexed) |
| `per_page` | integer | `50` | Number of records per page |

### Paginated Response Format

```json
{
    "status": "success",
    "page": 1,
    "per_page": 50,
    "total_count": 1234,
    "total_pages": 25,
    "data": [
        {
            "request_id": "REQ001",
            "first_name": "John",
            "last_name": "Doe",
            "health_facility": "CS Example",
            "final_result": "MTB Detected",
            ...
        }
    ]
}
```

### Example Requests

```
GET /tb/gx/patients/by_name/?first_name=Ana&page=1&per_page=20
GET /tb/gx/patients/by_facility/?health_facility=CS%20Mongue&page=2&per_page=50
GET /tb/gx/patients/by_sample_type/?sample_type=sputum&page=1&per_page=100
GET /tb/gx/patients/by_result_type/?result_type=detected&page=3&per_page=50
```

## Authentication

The API uses **JWT (JSON Web Tokens)** for authentication with two integration paths:

- Access tokens are configured to expire after **60 minutes**.

### Direct Login

Send `username` **or** `email` with the existing local password. If both
identifiers are sent, they must match the same unique local account. The API
checks the stored bcrypt hash; `user_id` is an identity, never a password.

```bash
curl -X POST http://localhost:5000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your_password"}'
```

Email-only example: `{"email": "admin@example.com", "password": "your_password"}`.
An identifier shared by multiple accounts returns HTTP 401; use a unique
username, or both identifiers if the pair is unique. No accounts are selected
arbitrarily or merged automatically. Identifiers are trimmed; password whitespace
is significant. Passwords must fit bcrypt's 72 UTF-8 byte limit.

Missing/non-string credentials return HTTP 400, incorrect or ambiguous
credentials return HTTP 401, and internal failures return a generic HTTP 500.
Login time and audit are saved together only after token creation succeeds.

The response includes a JWT token:

```json
{
    "message": "Login successful",
    "data": {
        "user_id": "...",
        "user_name": "admin",
        "first_name": "Admin",
        "last_name": "User",
        "email_address": "admin@example.com",
        "role": "Admin"
    },
    "token": "eyJhbGciOi...",
    "status": 200
}
```

### Using the Token

Include the token in the `Authorization` header for protected endpoints:

```bash
curl -H "Authorization: Bearer eyJhbGciOi..." \
  http://localhost:5000/tb/gx/patients/by_name/?first_name=Ana
```

### Clerk Integration

The API supports [Clerk](https://clerk.com/) as an external identity provider via webhook events at `/auth/clerk`. When a user authenticates through Clerk:

1. **New users** are provisioned in the local database with the `global` role, after Svix signature verification
2. **Existing active users** have their session recorded; the webhook never issues an API access token
3. **User updates/deletions** from Clerk are synced without reactivating disabled local accounts
4. Successful events use `UserLogs`; deactivation and its audit share one transaction and are recorded once per state change

Clerk RS256 bearer tokens and Svix webhook verification remain independent of
local password login. Local login does not call Clerk. New Clerk accounts are
provisioned with a random local secret, rather than their public `user_id`; an
Admin can assign a local password later. Existing passwords and roles are
preserved on session/profile events. Legacy accounts whose local password was
their public identifier cannot use that value for local login and need an Admin
password update; their Clerk authentication continues to work.

### Roles

The following stored-role rules apply with `PERMISSIONS_ENFORCED` off. With
`PERMISSIONS_ENFORCED=1`, verified Clerk `openldr` claims determine access instead:
`dashboards` (`vl`, `eid`, `tb`, `ad`), `patientData` and `admin` are independent.
The SQL account must still exist and be active on every protected data request.
An assigned dashboard grants its reports; patient rows also require `patientData`.
Shared dictionaries require any dashboard and suggestions require their
dashboard/family. A local `user` or `global` role no longer blocks an explicit
Clerk permission. Missing permissions give no access. See the
[two access matrices](docs/access-control.md).

Before enabling enforcement, follow the [account transition runbook](docs/permissions-rollout.md).
The migration defaults to a read-only preview, requires active SQL accounts,
preserves existing permission keys and unrelated metadata, and grants admin only
to a unique verified primary email. Renew Clerk JWTs and check the `openldr` claim
with `python -m tools.check_clerk_token token.txt --permissions` before activation.
Service account names are limited to 46 characters so `svc-NAME` fits `user_id`.

Clerk permission changes take effect in renewed JWTs; SQL deactivation is
checked on the next request even with a previously issued JWT or cached report.
API service tokens must match an active `svc-NAME` row and an allowlisted
`user_name`. They only read reports and dictionaries, never patients, suggestions,
tracking events or administrative operations, even if the stored role is Admin.
Unknown namespaces are denied in enforced mode. AD requires an explicit Clerk
grant; service accounts have no AD grant in either mode, even with SQL Admin.

- **vl**, **dpi**, **tb_gx**, **tb_cl**, **ad** — Reports for the assigned subdivision.
- **global** — Reports across all subdivisions, without user-management privileges.
- **Admin** — All report access, existing privileged patient views and user management.
- **user** — Unassigned legacy/provisioning role; an Admin must assign a subdivision before report access.

Each account has one stored role. `dpi` uses the existing `/hiv/eid/*` URLs,
`tb_gx` uses `/tb/gx/*`, and `tb_cl` uses `/tb/cultura/*`. AD permissions reserve
`/hiv/ad/*`; CD4 reporting follows the production module pattern in 4.0.0. With enforcement off, the API checks the stored role on
each request, before the report cache, using the verified JWT subject. A role
claim in a token cannot override the local account. Cross-subdivision requests
return 403. Shared `/dict/*` endpoints now require an authenticated, assigned role.

Existing Admin restrictions on patient searches, VL single-facility aggregates
and drill-downs returning individual records are preserved. See the
[access matrix and assignment procedure](docs/access-control.md), including
the rollout step for existing `user` accounts. Swagger remains full public
documentation; access to the documented data is enforced separately.

### Creating users

In legacy mode, `POST /auth/create` requires an API JWT and an active caller whose stored role
is exactly `Admin`. A role claimed in the JWT or supplied in the request does
not grant this permission. Missing/inactive local accounts return HTTP 401;
other stored roles return HTTP 403 before any user is created.

The existing required fields remain `username`, `first_name`, `last_name`,
`password`, `confirm_password`, `email` and `role`. Supported roles are `Admin`,
`global`, `vl`, `dpi`, `tb_gx`, `tb_cl`, `ad` and unassigned `user`. Input is
normalised case-insensitively and surrounding whitespace is ignored. Unsupported roles and
invalid creation data return HTTP 400. Existing stored roles are unchanged.
Successful creation retains HTTP 200 and the existing response payload.
Unexpected creation failures return HTTP 500 with a generic message.

The signed Clerk webhook uses a separate internal provisioning service that
always assigns `global`, without requiring an existing local Admin. The public
creation endpoint cannot select this path through request fields. Signed Clerk
profile updates preserve locally assigned roles and passwords. Admin can assign
roles through `PUT /auth/update` while omitting both password fields to keep the
existing password. The local
login and Clerk credential validation is recorded as stage 3 in the
[priority improvement record](docs/priority-improvements.md).

### Deactivating users

Apply the [SQL Server 2014 migration](sql/auth/001_add_user_is_active.sql) manually
**before deploying this API version**, then run the
[read-only verification](sql/auth/002_verify_user_is_active.sql). It adds
`Utils.dbo.openldr_api_user_users.is_active BIT NOT NULL` with
`DF_openldr_api_user_users_is_active DEFAULT (1)`. Existing accounts become
active on first application; reapplying preserves saved inactive states and
timestamps. The model uses the declared `user_id NVARCHAR(50)` primary key,
retains the legacy numeric `id` and maps `is_active` to a boolean.

In legacy mode, `DELETE /auth/delete` keeps its existing Admin permission, HTTP 200 and success
payload, including the legacy message `User deleted successfully`. It now sets
`is_active = 0` and `updated_at` only where the target `user_id` is active. A retry
by an active Admin succeeds without changing that timestamp or adding another
transition audit. No row or audit history is physically removed.

Password login accepts active accounts only and uses the same generic 401 for
inactive/invalid credentials. Every protected request rechecks account existence
and state in the database, before report cache or business services. API and
Clerk JWTs issued before deactivation are refused on the next request after
commit. There is no local refresh endpoint; refresh tokens cannot be used as
access tokens. Operational lists/lookups hide inactive accounts; internal
history lookups may explicitly include them without exposing a public bypass.

The [deactivation and deployment guide](docs/user-deactivation.md) contains the
file inventory, audit behaviour, tests, SQL Server validation results,
and the publication order. No production migration is executed automatically.

## Getting Started

### Prerequisites

- Python 3.10+
- SQL Server (via `pyodbc`)
- Virtual environment (recommended)

### Installation

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd OpenLDR_API
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv .env
   # Windows
   .env\Scripts\activate
   # Linux/macOS
   source .env/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Configure the application:
   - Configuration is loaded from `configs/paths.py`.
   - On Windows and Linux, process environment variables override `configs/configs.ini`; the INI supplies unset values.
   - Copy `configs/configs.ini.example` to `configs/configs.ini` or set the variables listed in `.env.example` in the service/container environment.
   - The app uses `get_sqlalchemy_binds("cdr")` and validates the active SQL configuration before creating its engines.
   - Ensure the Flask secret, database credentials, and Clerk settings are configured. Python does not automatically load `.env` files.

5. Run the application:
   ```bash
   python app.py
   ```

6. Access the API documentation at: `http://localhost:5000/apidocs/`

## Deployment

Follow the [release checklist](docs/release-checklist.md): validate in test,
apply/verify account and usage migrations before the API, prepare accounts and
claims, deploy and restart every worker, then check authorized/denied requests.
Version 4.1.0 introduces no new SQL migration. The new VL reports use existing
columns; validate their [group mappings and requests](docs/vl-test-dimensions.md). Configure the existing AD bind
for `HivAdvancedDisease.dbo.CD4` and verify the [corrected CD4 contract](docs/cd4-api.md). Consumers must remove date_basis/test_date_basis, age_group, facility_type and
disaggregation from CD4 requests and use the corresponding fixed-date report.
Location selections drive drill-down; CD4FinalResult remains the only result
source. Low CD4 means <200 cells/mm3, not viral-load suppression or positivity.
Other modules keep their contracts. This breaking CD4 request change explains
the major version. Source-row sample counts and distinct-patient indicators
are separate, documented units.

Swagger reads this checkout's branch at startup, including linked worktrees:
`izi` uses `localhost:5000` / `http,https`; `dev` uses `dev.openldr.org.mz` /
`https,http`; production (`master`, also `main`, `prod`, `production`) uses
`api.openldr.org.mz` / `https,http`. No source edit is needed when changing branches.
Restart the service after changing a checkout. The target branch must contain
this version of the implementation.

`OPENLDR_ENV=izi|dev|prod` selects a profile explicitly for detached or packaged
deployments without Git metadata. `SWAGGER_HOST` and `SWAGGER_SCHEMES` override
individual values. Blank values retain the selected profile; unknown branches
or missing Git metadata fall back to the local profile. These settings and
`PERMISSIONS_ENFORCED` are process-only, not INI keys. Python does not load `.env`
automatically. See the [public contract](docs/api-contract.md).

### Production (Waitress + NSSM on Windows)

```bash
waitress-serve --host=127.0.0.1 --port=9001 app:app
```

To register as a Windows service using NSSM:

- **Path**: `<venv>\Scripts\python.exe`
- **Startup Directory**: `<project_root>\`
- **Arguments**: `-m waitress --host=127.0.0.1 --port=9001 app:app`
- **Service Name**: `OpenLDR_API`

### Docker

```bash
docker-compose up --build -d
```

## Environment Setup

### Configuration sources (Windows and Linux)

`configs/paths.py` reads process environment variables first, then `configs/configs.ini`, then the setting's default. This order applies to SQL, Flask, Clerk and SMTP settings on both platforms. INI values are literal, including `%` in passwords. An explicitly empty environment variable overrides the INI; a required SQL value left empty causes a configuration error.

Use `configs/configs.ini.example` for the INI keys and `.env.example` for environment names. The Python application does not load `.env` automatically. Docker Compose reads it when configured through `env_file`; for Waitress/NSSM set service environment variables or fill the INI and restart the service.

The CDR configuration used by `app.py` requires:

| Environment variable | INI section/key |
| --- | --- |
| `CDR_DOMAIN` | `[Domains] cdr` |
| `DB_USER`, `DB_PASSWORD` | `[Databases] database_user`, `database_password` |
| `DB_VL_DATA`, `DB_DPI`, `DB_HIV_AD` | `[Databases] ViralLoadData`, `Dpi`, `HivAdvancedDisease` |
| `DB_TB_DATA`, `DB_DICT`, `DB_USERS` | `[Databases] TBData`, `Dictionary`, `Users` |
| `DB_REPORT_DATA` | `[Databases] ReportData` |

Set the Flask secret and the Clerk/SMTP settings required by the enabled features too. Unused local/cloud hosts do not need to be configured for CDR startup.

`get_sqlalchemy_binds("cdr")` validates all seven CDR binds before engines are created. Tools can select fewer, for example `get_sqlalchemy_binds("cdr", ["vl"])`. Supported environments are `local`, `cdr` and `cloud`. Errors identify missing setting names without printing credentials. The historical `SQLALCHEMY_BINDS_*` dictionaries remain available and contain only completely configured binds; application startup and the connection checker use the validated getter.

### ReportData and SQL Server hosts

`DB_REPORT_DATA` / `[Databases] ReportData` selects the reporting database, including the weekly VL `Resume` table. It can use its own server and login:

| Environment variable | INI section/key | Empty or unset value |
| --- | --- | --- |
| `REPORT_DATA_HOST` | `[Databases] report_data_host` | Selected environment's host |
| `REPORT_DATA_USER` | `[Databases] report_data_user` | `DB_USER` / `database_user` |
| `REPORT_DATA_PASSWORD` | `[Databases] report_data_password` | `DB_PASSWORD` / `database_password` |

These three optional overrides keep their existing fallback behaviour. Selecting only `reportData` with its own host and credentials does not require the main SQL settings.

For a named instance, use `sql.example.test\SQLEXPRESS`. For a fixed TCP port, use `tcp:sql.example.test,1433` without the instance suffix. The configured hostname must resolve from the service/container network.

### Database/driver notes

- SQL Server is required for normal operation.
- Connection strings use `ODBC Driver 18 for SQL Server` through an explicit `odbc_connect` string.
- ODBC encryption is enabled with `Encrypt=yes` and `TrustServerCertificate=yes`.
- MARS is disabled with `MARS_Connection=No`.
- The application name sent to SQL Server is `OpenLDR API`.
- ODBC values containing delimiters, braces or surrounding spaces are escaped while preserving their contents.
- ODBC pooling is enabled by default. For diagnostics, `SQL_ODBC_POOLING=false` sets the process-wide `pyodbc.pooling` before connections are opened. No `Pooling` or `Connection Timeout` attribute is added to the ODBC string.
- SQLAlchemy pooling is independent and stays enabled by default with `pool_pre_ping=True` and `pool_recycle=1800`. Set `SQLALCHEMY_DISABLE_POOLING=true` to use `NullPool`.
- The existing `SQL_QUERY_TIMEOUT` variable (default `180`) is passed to `pyodbc.connect(timeout=...)` through SQLAlchemy. It controls connection/login timeout, despite its historical name; it does not configure statement execution timeout.
- Check the selected CDR databases with `python scripts/check_mssql_connection.py --bind vl` (or `--bind all` for VL, EID and TB). The script validates configuration first, then reads server identity and row counts, printing progress before connecting, checking SQL and counting rows. Failures return exit code 1 and print the error class, SQLSTATE and fixed guidance for recognised errors, without driver exception text or credentials. Error 17892 means login failed during LOGON trigger execution and needs investigation by the CDR administrator. The displayed `login_timeout` comes from `SQL_QUERY_TIMEOUT`; it does not limit row-count execution time.
- Confirm network access to the configured SQL Server hosts.

## Testing

The repository includes pytest tests in `tests/`.

```bash
# Unit-style utility tests
python -m pytest tests/test_utils.py

# SQL configuration and application route registration (no SQL Server needed)
python -m pytest tests/test_database_config.py tests/tb/test_tb_cultura_api_module.py -q

# Full test suite
python -m pytest -q

# Full route/Swagger coverage, version and policy classification; no live SQL
python -m tools.check_api_contract

# Optional live integration checks (requires DB connectivity)
python tests/test_hiv_endpoints.py
```

Without the explicit disposable SQL test variables, pytest uses mocks/SQLite
and skips native SQL integration; that run does not verify SQL Server
connectivity. For real SQL Server 2014 certification, follow the
[SQL validation runbook](docs/sqlserver-validation.md) and run
`python -m tools.validate_sqlserver_stage` before the full suite. Stage 4
validates synthetic accounts/events in a rolled-back transaction, independently
of production indicator values. Password login, Clerk coexistence and VL access
across every registered reporting GET route can be checked with
`python -m pytest tests/test_login.py tests/test_vl_role_route_access.py -q`.
These checks use synthetic credentials, locally signed tokens and replaced
report services. See [priority improvement stages](docs/priority-improvements.md)
for the earlier validation record and separate read-only account check.

## Troubleshooting

### Common Issues

#### Database Connection Errors
- **Issue**: `InterfaceError: ('IM002', '[IM002] [Microsoft][ODBC Driver Manager] Data source name not found'`
- **Solution**: Install ODBC Driver 18 for SQL Server and verify connection string format

#### JWT Token Issues
- **Issue**: `401 Unauthorized` despite valid login
- **Solution**: Check `SECRET_KEY` configuration and token expiration time

#### CORS Issues
- **Issue**: Browser blocks API requests from frontend
- **Solution**: Verify `Flask-CORS` configuration and allowed origins

#### Performance Issues
- **Issue**: Slow response times on large datasets
- **Solution**: Use pagination, optimize database queries, add indexes

### Debug Mode

Use debug mode only in isolated development with synthetic data. Keep it disabled
when handling clinical requests, along with SQLAlchemy SQL echo:

```python
# In app.py
app.run(debug=False)
```

### Logging

Reporting diagnostics identify the registered route, HTTP error code and/or
exception class. They omit exception messages, tracebacks, raw SQL, query
parameters, patient records and bearer tokens, including values retained in
logging arguments. Patient services return generic 500 errors and do not print
queries or search filters. Authorised Admin responses keep their existing data.

```python
import logging
logging.basicConfig(level=logging.INFO)
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
```

Investigate using the timestamp, route, status and exception class; reproduce
failures with synthetic data. Keep SQL echo and SQL parameter logging disabled
for clinical traffic. Configure proxy/server access logs separately to omit
query strings and authentication headers, since patient searches use GET filters.
Existing logs are not removed by this change. See
[patient log privacy](docs/patient-log-privacy.md) for scope and regression checks.

## Error Handling

The API uses standard HTTP status codes:

| Code | Description |
|------|-------------|
| 200 | Success |
| 400 | Invalid Parameters |
| 401 | Unauthorized (missing or invalid token) |
| 403 | Forbidden (insufficient role permissions) |
| 404 | Resource Not Found |
| 500 | Internal Server Error |

### Error Response Format

Reporting and dictionary endpoints return the actual HTTP error status. Service
4xx errors retain their public message; `InvalidParameter` returns HTTP 400.
Parser validation keeps the existing Flask-RESTful `message` object identifying
the invalid field. Successful lists and paginated objects keep their current
shape, including empty results.

All reporting/dictionary 5xx responses contain only this generic envelope:

```json
{
    "status": "error",
    "code": 500,
    "message": "An error occurred"
}
```

An explicit service/HTTP error such as 503 retains that HTTP status and code;
unexpected exceptions and invalid service error codes become 500. Internal SQL,
driver messages, traces and partial data are not included in 5xx responses.
Authentication endpoints retain their documented `status`/`error`/`message`
contract.

### Permission Error Example

```json
{
    "status": "error",
    "code": 403,
    "message": "Access denied for this role"
}
```

### Report Cache and Errors

Authorization uses the current stored role before every cache lookup. The shared
cache still covers default aggregate VL, EID and TB GX reports; dictionaries,
TB culture, patient lists and single-facility requests remain live. Existing
date windows, filter rules and the default 24-hour maximum age are preserved.

Only successful report arrays/objects are stored. Cached error bodies, malformed
envelopes, mismatched keys, invalid timestamps and expired entries are misses:
the API calculates the report again. Cache lookup/write failures also fall back
to the live response. A failed report keeps its real HTTP error status and is
never stored or returned as a cache hit. Failed atomic writes preserve the
previous entry and clean up temporary files.

`X-Report-Cache: HIT` means a validated cached success was served; `MISS` means a
successful live result was stored. `X-Report-Computed-At` gives its timestamp.
Bypassed/unavailable caches and error responses omit these headers. The warm-up
ignores malformed entries while retaining valid old keys for recomputation.
No cache purge or database migration is required for this change.

See [reporting errors and cache behaviour](docs/reporting-errors-and-cache.md)
and [stage 4 validation](docs/priority-improvements.md#etapa-4--erros-http-e-cache)
for the contract, regression checks and validation limits.
