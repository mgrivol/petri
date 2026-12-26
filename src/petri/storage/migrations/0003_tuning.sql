-- What the researcher told petri about the plate, as JSON: see domain/tuning.py. NULL
-- when nothing was set. A photograph has what the next automatic count will use, and an
-- automatic count has what it did use.
ALTER TABLE plates ADD COLUMN tuning TEXT;
ALTER TABLE revisions ADD COLUMN tuning TEXT;
