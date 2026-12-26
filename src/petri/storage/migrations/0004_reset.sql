-- When everything known about the photograph was last erased. NULL when it never was.
-- It counts as not started until something is saved about it again.
ALTER TABLE plates ADD COLUMN reset_at TEXT;
