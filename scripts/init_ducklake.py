"""Creates the local DuckLake catalog and the `ticks` table (design.md §2.3).

Infrastructure setup only — WP0's scope. The actual ingestion/query code that
reads and writes through this table is data/storage.py (WP1); this script's
job is just to make sure the catalog and table exist with the right shape
before WP1 starts writing to it.

Usage: uv run python scripts/init_ducklake.py
"""

import os

import duckdb

DUCKLAKE_PATH = os.environ.get("DUCKLAKE_PATH", "./ducklake")

CREATE_TICKS_TABLE = """
CREATE TABLE IF NOT EXISTS ticks (
    instrument_id VARCHAR NOT NULL,
    ts            TIMESTAMP NOT NULL,
    bid           DECIMAL(18, 8) NOT NULL,
    ask           DECIMAL(18, 8) NOT NULL,
    bid_size      DECIMAL(18, 8),
    ask_size      DECIMAL(18, 8)
);
"""


def main() -> None:
    os.makedirs(DUCKLAKE_PATH, exist_ok=True)
    db_path = os.path.join(DUCKLAKE_PATH, "catalog.duckdb")
    con = duckdb.connect(db_path)
    try:
        con.execute(CREATE_TICKS_TABLE)
    finally:
        con.close()
    print(f"DuckLake catalog ready at {db_path}")


if __name__ == "__main__":
    main()
