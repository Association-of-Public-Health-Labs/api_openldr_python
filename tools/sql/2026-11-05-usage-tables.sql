/*
Usage and audit tables, SQL Server 2014. Apply manually in TEST before publishing.
Target: Utils.dbo, the users database. Reapplication preserves rows and identities.
Existing incompatible schema/defaults/indexes fail transactionally; no automatic repairs.
*/
USE [Utils];
GO
SET NOCOUNT ON;
SET XACT_ABORT ON;
BEGIN TRY
    BEGIN TRANSACTION;
    IF DB_NAME() <> N'Utils'
        THROW 51100, 'Usage migration refused: the current database must be Utils.', 1;

    IF OBJECT_ID(N'dbo.openldr_usage_events', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.openldr_usage_events (
            id          BIGINT IDENTITY(1,1) NOT NULL CONSTRAINT PK_openldr_usage_events PRIMARY KEY,
            user_id     NVARCHAR(250) NOT NULL,
            dashboard   NVARCHAR(20)  NOT NULL,
            page        NVARCHAR(250) NOT NULL,
            occurred_at DATETIME      NOT NULL CONSTRAINT DF_openldr_usage_events_occurred_at DEFAULT (GETUTCDATE())
        );
    END

    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_openldr_usage_events_occurred_dashboard' AND object_id = OBJECT_ID(N'dbo.openldr_usage_events'))
        EXEC sys.sp_executesql N'CREATE INDEX IX_openldr_usage_events_occurred_dashboard ON dbo.openldr_usage_events (occurred_at, dashboard);';

    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_openldr_usage_events_user_occurred' AND object_id = OBJECT_ID(N'dbo.openldr_usage_events'))
        EXEC sys.sp_executesql N'CREATE INDEX IX_openldr_usage_events_user_occurred ON dbo.openldr_usage_events (user_id, occurred_at);';

    IF OBJECT_ID(N'dbo.openldr_patient_access_log', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.openldr_patient_access_log (
            id          BIGINT IDENTITY(1,1) NOT NULL CONSTRAINT PK_openldr_patient_access_log PRIMARY KEY,
            user_id     NVARCHAR(250) NOT NULL,
            dashboard   NVARCHAR(20)  NOT NULL,
            endpoint    NVARCHAR(250) NOT NULL,
            row_count   INT           NOT NULL,
            occurred_at DATETIME      NOT NULL CONSTRAINT DF_openldr_patient_access_log_occurred_at DEFAULT (GETUTCDATE())
        );
    END

    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_openldr_patient_access_log_occurred_dashboard' AND object_id = OBJECT_ID(N'dbo.openldr_patient_access_log'))
        EXEC sys.sp_executesql N'CREATE INDEX IX_openldr_patient_access_log_occurred_dashboard ON dbo.openldr_patient_access_log (occurred_at, dashboard);';

    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_openldr_patient_access_log_user_occurred' AND object_id = OBJECT_ID(N'dbo.openldr_patient_access_log'))
        EXEC sys.sp_executesql N'CREATE INDEX IX_openldr_patient_access_log_user_occurred ON dbo.openldr_patient_access_log (user_id, occurred_at);';

    IF OBJECT_ID(N'dbo.openldr_admin_audit_log', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.openldr_admin_audit_log (
            id             BIGINT IDENTITY(1,1) NOT NULL CONSTRAINT PK_openldr_admin_audit_log PRIMARY KEY,
            actor_user_id  NVARCHAR(250) NOT NULL,
            action         NVARCHAR(50)  NOT NULL,
            target_user_id NVARCHAR(250) NULL,
            changes        NVARCHAR(MAX) NULL, -- JSON text; SQL Server 2014 has no JSON type
            occurred_at    DATETIME      NOT NULL CONSTRAINT DF_openldr_admin_audit_log_occurred_at DEFAULT (GETUTCDATE())
        );
    END

    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_openldr_admin_audit_log_actor_occurred' AND object_id = OBJECT_ID(N'dbo.openldr_admin_audit_log'))
        EXEC sys.sp_executesql N'CREATE INDEX IX_openldr_admin_audit_log_actor_occurred ON dbo.openldr_admin_audit_log (actor_user_id, occurred_at);';

    -- Validate existing objects instead of silently accepting incompatible schemas.
    DECLARE @columns TABLE
    (
        table_name SYSNAME, column_name SYSNAME, type_name SYSNAME,
        max_length SMALLINT, is_nullable BIT, is_identity BIT
    );
    INSERT INTO @columns VALUES
        (N'openldr_usage_events', N'id', N'bigint', 8, 0, 1),
        (N'openldr_usage_events', N'user_id', N'nvarchar', 500, 0, 0),
        (N'openldr_usage_events', N'dashboard', N'nvarchar', 40, 0, 0),
        (N'openldr_usage_events', N'page', N'nvarchar', 500, 0, 0),
        (N'openldr_usage_events', N'occurred_at', N'datetime', 8, 0, 0),
        (N'openldr_patient_access_log', N'id', N'bigint', 8, 0, 1),
        (N'openldr_patient_access_log', N'user_id', N'nvarchar', 500, 0, 0),
        (N'openldr_patient_access_log', N'dashboard', N'nvarchar', 40, 0, 0),
        (N'openldr_patient_access_log', N'endpoint', N'nvarchar', 500, 0, 0),
        (N'openldr_patient_access_log', N'row_count', N'int', 4, 0, 0),
        (N'openldr_patient_access_log', N'occurred_at', N'datetime', 8, 0, 0),
        (N'openldr_admin_audit_log', N'id', N'bigint', 8, 0, 1),
        (N'openldr_admin_audit_log', N'actor_user_id', N'nvarchar', 500, 0, 0),
        (N'openldr_admin_audit_log', N'action', N'nvarchar', 100, 0, 0),
        (N'openldr_admin_audit_log', N'target_user_id', N'nvarchar', 500, 1, 0),
        (N'openldr_admin_audit_log', N'changes', N'nvarchar', -1, 1, 0),
        (N'openldr_admin_audit_log', N'occurred_at', N'datetime', 8, 0, 0);

    IF EXISTS
    (
        SELECT 1 FROM @columns AS expected
        LEFT JOIN sys.columns AS actual
          ON actual.object_id = OBJECT_ID(N'dbo.' + expected.table_name, N'U')
         AND actual.name = expected.column_name
        WHERE actual.column_id IS NULL
           OR TYPE_NAME(actual.user_type_id) <> expected.type_name
           OR actual.max_length <> expected.max_length
           OR actual.is_nullable <> expected.is_nullable
           OR actual.is_identity <> expected.is_identity
           OR actual.is_computed <> 0
    )
        THROW 51101, 'Usage migration refused: incompatible columns; review schema manually.', 1;

    DECLARE @tables TABLE (table_name SYSNAME, default_name SYSNAME);
    INSERT INTO @tables VALUES
        (N'openldr_usage_events', N'DF_openldr_usage_events_occurred_at'),
        (N'openldr_patient_access_log', N'DF_openldr_patient_access_log_occurred_at'),
        (N'openldr_admin_audit_log', N'DF_openldr_admin_audit_log_occurred_at');

    IF EXISTS
    (
        SELECT 1 FROM @tables AS expected
        WHERE NOT EXISTS
        (
            SELECT 1 FROM sys.indexes AS i
            JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
            JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
            WHERE i.object_id = OBJECT_ID(N'dbo.' + expected.table_name, N'U')
              AND i.is_primary_key = 1 AND ic.key_ordinal = 1 AND c.name = N'id'
              AND NOT EXISTS
              (
                  SELECT 1 FROM sys.index_columns AS extra
                  WHERE extra.object_id = i.object_id AND extra.index_id = i.index_id AND extra.key_ordinal > 1
              )
        )
    )
        THROW 51102, 'Usage migration refused: expected a single-column id primary key.', 1;

    IF EXISTS
    (
        SELECT 1 FROM @tables AS expected
        JOIN sys.columns AS c ON c.object_id = OBJECT_ID(N'dbo.' + expected.table_name, N'U') AND c.name = N'occurred_at'
        LEFT JOIN sys.default_constraints AS dc ON dc.object_id = c.default_object_id
        WHERE dc.object_id IS NULL OR dc.name <> expected.default_name
           OR UPPER(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(dc.definition,
              N'(', N''), N')', N''), N' ', N''), NCHAR(9), N''), NCHAR(10), N''), NCHAR(13), N'')) <> N'GETUTCDATE'
    )
        THROW 51103, 'Usage migration refused: expected the named GETUTCDATE defaults.', 1;

    DECLARE @indexes TABLE (table_name SYSNAME, index_name SYSNAME, first_column SYSNAME, second_column SYSNAME);
    INSERT INTO @indexes VALUES
        (N'openldr_usage_events', N'IX_openldr_usage_events_occurred_dashboard', N'occurred_at', N'dashboard'),
        (N'openldr_usage_events', N'IX_openldr_usage_events_user_occurred', N'user_id', N'occurred_at'),
        (N'openldr_patient_access_log', N'IX_openldr_patient_access_log_occurred_dashboard', N'occurred_at', N'dashboard'),
        (N'openldr_patient_access_log', N'IX_openldr_patient_access_log_user_occurred', N'user_id', N'occurred_at'),
        (N'openldr_admin_audit_log', N'IX_openldr_admin_audit_log_actor_occurred', N'actor_user_id', N'occurred_at');

    IF EXISTS
    (
        SELECT 1 FROM @indexes AS expected
        LEFT JOIN sys.indexes AS i
          ON i.object_id = OBJECT_ID(N'dbo.' + expected.table_name, N'U') AND i.name = expected.index_name
        WHERE i.index_id IS NULL OR i.type <> 2 OR i.is_unique <> 0 OR i.is_disabled <> 0 OR i.has_filter <> 0
           OR (SELECT COUNT(*) FROM sys.index_columns AS k
               WHERE k.object_id = i.object_id AND k.index_id = i.index_id AND k.key_ordinal > 0) <> 2
           OR NOT EXISTS
           (
               SELECT 1 FROM sys.index_columns AS k JOIN sys.columns AS c
                 ON c.object_id = k.object_id AND c.column_id = k.column_id
               WHERE k.object_id = i.object_id AND k.index_id = i.index_id
                 AND k.key_ordinal = 1 AND k.is_descending_key = 0 AND c.name = expected.first_column
           )
           OR NOT EXISTS
           (
               SELECT 1 FROM sys.index_columns AS k JOIN sys.columns AS c
                 ON c.object_id = k.object_id AND c.column_id = k.column_id
               WHERE k.object_id = i.object_id AND k.index_id = i.index_id
                 AND k.key_ordinal = 2 AND k.is_descending_key = 0 AND c.name = expected.second_column
           )
    )
        THROW 51104, 'Usage migration refused: incompatible indexes; review definitions manually.', 1;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO
