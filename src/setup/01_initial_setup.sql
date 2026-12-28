-- Project Meridian, Section 5: initial setup for trainee 08 (prod catalog)
-- Run once in the SQL Editor.

-- 1. Confirm identity and the sample data
SELECT current_user() AS me, current_version() AS dbsql_version;
SHOW SCHEMAS IN samples;

-- 2. Catalog for the project
CREATE CATALOG IF NOT EXISTS meridian_t08
  COMMENT 'Project Meridian capstone, trainee 08';
USE CATALOG meridian_t08;

-- 3. One schema per layer, plus security and operations
CREATE SCHEMA IF NOT EXISTS landing COMMENT 'Raw file drops';
CREATE SCHEMA IF NOT EXISTS bronze  COMMENT 'Append-only raw tables';
CREATE SCHEMA IF NOT EXISTS silver  COMMENT 'Validated, conformed tables';
CREATE SCHEMA IF NOT EXISTS gold    COMMENT 'Business-ready models and metric views';
CREATE SCHEMA IF NOT EXISTS gov     COMMENT 'Security functions and entitlement tables';
CREATE SCHEMA IF NOT EXISTS ops     COMMENT 'Data quality results and monitoring';

-- 4. Managed Volume for incoming files
CREATE VOLUME IF NOT EXISTS landing.raw_files
  COMMENT 'Landing zone for batch file drops';

-- 5. Check
SHOW SCHEMAS IN meridian_t08;
SHOW VOLUMES IN meridian_t08.landing;
