-- Put the starter entitlement back: warehouse 1. No screenshot needed
UPDATE meridian_t08_dev.gov.entitlements SET access_level = 'warehouse', access_value = '1' WHERE user_name = current_user();
