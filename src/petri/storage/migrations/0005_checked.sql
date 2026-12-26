-- Whether the researcher checked a step: 1 or 0 as they said, NULL when they did not
-- say. See `Photograph.is_checked`, which then goes by the work they did. A new count
-- has not been checked, while the other two steps belong to the photograph.
ALTER TABLE plates ADD COLUMN outline_checked INTEGER;
ALTER TABLE plates ADD COLUMN tuning_checked INTEGER;
ALTER TABLE revisions ADD COLUMN checked INTEGER;
