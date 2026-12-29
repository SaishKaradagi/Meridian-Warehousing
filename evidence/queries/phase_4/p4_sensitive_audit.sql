-- Every column tagged confidential and its protection.
-- Gold: MASKED. Other layers: NO ACCESS, because consumers have no grant there. UNPROTECTED must never appear
SELECT * FROM meridian_t08_dev.gov.sensitive_column_audit ORDER BY status, schema_name;
