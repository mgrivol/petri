-- The version of the detector that found the starting markers. NULL when a person made
-- the count. `source` stays 'manual', as SQLite cannot change its CHECK in place.
ALTER TABLE revisions ADD COLUMN detector TEXT;
-- The edge of the colony at each starting marker, by marker ID: [[x, y], ...].
ALTER TABLE revisions ADD COLUMN shapes TEXT NOT NULL DEFAULT '{}';
