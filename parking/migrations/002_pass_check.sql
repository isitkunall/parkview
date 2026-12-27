-- D-017: when staff first checked a booking pass. Codes and pictures are never stored.
CREATE TABLE pass_check (
  allocation_id TEXT PRIMARY KEY REFERENCES allocation(id),
  first_checked_ms INTEGER NOT NULL
) STRICT;
