-- Tags on the six schemas and on every sensitive column
SELECT 'schema' AS tagged, schema_name AS object, tag_name, tag_value
FROM meridian_t08_dev.information_schema.schema_tags WHERE tag_name LIKE 't08%'
UNION ALL
SELECT 'column', concat_ws('.', schema_name, table_name, column_name), tag_name, tag_value
FROM meridian_t08_dev.information_schema.column_tags WHERE tag_name LIKE 't08%'
ORDER BY tagged, object, tag_name;
