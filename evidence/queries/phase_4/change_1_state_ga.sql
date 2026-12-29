-- Give yourself the whole state GA instead of one warehouse. No screenshot needed
UPDATE meridian_t08_dev.gov.entitlements SET access_level = 'state', access_value = 'GA' WHERE user_name = current_user();
