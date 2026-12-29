-- Unused. petri once let the researcher tick each step as checked: 1 or 0 as they said,
-- NULL when they did not say. Existing data folders have these columns.
ALTER TABLE plates ADD COLUMN outline_checked INTEGER;
ALTER TABLE plates ADD COLUMN tuning_checked INTEGER;
ALTER TABLE revisions ADD COLUMN checked INTEGER;
