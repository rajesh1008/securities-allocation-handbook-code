PRAGMA foreign_keys=ON;
CREATE TABLE lots(lot_id TEXT PRIMARY KEY NOT NULL,owner_id TEXT NOT NULL,
 denomination INTEGER NOT NULL CHECK(denomination>0),value_date TEXT NOT NULL,
 cash_currency TEXT NOT NULL,known_at TEXT NOT NULL) STRICT;
CREATE TABLE terms(lot_id TEXT NOT NULL REFERENCES lots,eligible_basis TEXT NOT NULL,
 haircut_bp INTEGER NOT NULL CHECK(haircut_bp BETWEEN 0 AND 10000),proceeds_at TEXT NOT NULL,
 effective_at TEXT NOT NULL,known_at TEXT NOT NULL, PRIMARY KEY(lot_id,effective_at,known_at)) STRICT;
CREATE TABLE status(lot_id TEXT NOT NULL REFERENCES lots,free_units INTEGER NOT NULL,
 pledge_id TEXT,effective_at TEXT NOT NULL,known_at TEXT NOT NULL,
 CHECK((free_units=1 AND pledge_id IS NULL) OR (free_units=0 AND length(coalesce(pledge_id,''))>0)),
 PRIMARY KEY(lot_id,effective_at,known_at)) STRICT;
CREATE TABLE decision(candidate_id TEXT PRIMARY KEY NOT NULL,constraint_version TEXT NOT NULL,
 solver_status TEXT NOT NULL,cutoff TEXT NOT NULL,receipt TEXT NOT NULL) STRICT;
