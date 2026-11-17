
PRAGMA foreign_keys=ON;
CREATE TABLE cells (
    cell_id TEXT PRIMARY KEY,
    lot_id TEXT NOT NULL,
    received_at TEXT NOT NULL,
    ocv_v REAL NOT NULL CHECK(ocv_v>0),
    ac_mohm REAL NOT NULL CHECK(ac_mohm>0)
);
CREATE TABLE packs (
    pack_id TEXT PRIMARY KEY,
    built_at TEXT NOT NULL,
    model TEXT NOT NULL
);
CREATE TABLE pack_cells (
    pack_id TEXT NOT NULL REFERENCES packs(pack_id),
    cell_id TEXT NOT NULL UNIQUE REFERENCES cells(cell_id),
    position INTEGER NOT NULL CHECK(position>0),
    PRIMARY KEY(pack_id, position)
);
CREATE TABLE inspections (
    inspection_id INTEGER PRIMARY KEY AUTOINCREMENT,
    pack_id TEXT NOT NULL REFERENCES packs(pack_id),
    stage TEXT NOT NULL CHECK(stage IN ('assembly','weld','eol')),
    attempt_no INTEGER NOT NULL CHECK(attempt_no>0),
    inspected_at TEXT NOT NULL,
    result TEXT NOT NULL CHECK(result IN ('PASS','FAIL')),
    defect_code TEXT,
    measurement_value REAL,
    measurement_unit TEXT,
    UNIQUE(pack_id,stage,attempt_no),
    CHECK((result='PASS' AND defect_code IS NULL) OR (result='FAIL' AND defect_code IS NOT NULL))
);
CREATE INDEX idx_packs_built_at ON packs(built_at);
CREATE INDEX idx_inspections_pack_stage ON inspections(pack_id,stage,attempt_no);
