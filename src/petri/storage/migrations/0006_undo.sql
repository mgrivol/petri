-- What undoing the change that made this revision gives back, as JSON:
--   carried: how many of its corrections were brought over from the one before it
--   plate: the columns of `plates` that it changed, with their earlier values
-- The revision itself is deleted, so that the one before it is the latest again. NULL
-- when only its corrections can be undone.
ALTER TABLE revisions ADD COLUMN undo TEXT;
