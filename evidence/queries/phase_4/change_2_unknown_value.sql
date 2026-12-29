-- Point your entitlement at a state that has no warehouse, so you are entitled to nothing. No screenshot needed
UPDATE meridian_t08_dev.gov.entitlements SET access_level = 'state', access_value = 'ZZ' WHERE user_name = current_user();
