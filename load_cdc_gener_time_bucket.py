"""Clone GENER_TIME_BUCKET rows from CASA_TB to CDC_TB."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382
SOURCE_TB = "CASA_TB"
TARGET_TB = "CDC_TB"

COLUMNS = [
    "partition_key",
    "periodicity",
    "row_id",
    "begin_date",
    "end_date",
    "band_begin",
    "begin_unit",
    "band_end",
    "end_unit",
    "begin_duration",
    "end_duration",
    "tb_type",
    "broken_period_type",
    "row_owner",
    "status4eyes",
    "fermat_id",
    "end_date_excluded",
    "adjust",
]


def connect():
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    o = cfg["oracle"]
    return oracledb.connect(
        user=o["username"],
        password=o["password"],
        host=o["host"],
        port=o["port"],
        service_name=o["service_name"],
    )


def set_triggers(cur, enable: bool) -> None:
    action = "ENABLE" if enable else "DISABLE"
    cur.execute(f"ALTER TABLE gener_time_bucket {action} ALL TRIGGERS")


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    cur.execute(
        "SELECT COUNT(*) FROM gener_time_bucket WHERE tb_type = :tb",
        {"tb": SOURCE_TB},
    )
    source_count = cur.fetchone()[0]
    if source_count == 0:
        raise RuntimeError(f"No GENER_TIME_BUCKET rows found for {SOURCE_TB}")

    cur.execute(
        "SELECT COUNT(*) FROM gener_time_bucket WHERE tb_type = :tb",
        {"tb": TARGET_TB},
    )
    target_before = cur.fetchone()[0]
    print(f"Source {SOURCE_TB}: {source_count} rows; target {TARGET_TB} before: {target_before}")

    col_list = ", ".join(COLUMNS)
    select_cols = ", ".join(
        f"'{TARGET_TB}' AS tb_type" if c == "tb_type" else c for c in COLUMNS
    )

    set_triggers(cur, False)
    try:
        cur.execute(
            "DELETE FROM gener_time_bucket WHERE tb_type = :tb",
            {"tb": TARGET_TB},
        )
        deleted = cur.rowcount
        cur.execute(
            f"""
            INSERT INTO gener_time_bucket ({col_list})
            SELECT {select_cols}
            FROM gener_time_bucket
            WHERE tb_type = :source_tb
            """,
            {"source_tb": SOURCE_TB},
        )
        inserted = cur.rowcount
        conn.commit()
        print(f"Deleted {deleted}, inserted {inserted} rows for {TARGET_TB}")
    finally:
        set_triggers(cur, True)

    cur.execute(
        """
        SELECT periodicity, row_id, begin_date, end_date, band_end, end_unit, tb_type
        FROM gener_time_bucket
        WHERE tb_type = :tb
        ORDER BY periodicity, row_id
        """,
        {"tb": TARGET_TB},
    )
    rows = cur.fetchall()
    print(f"\nVerify {TARGET_TB} ({len(rows)} rows):")
    for row in rows:
        print(f"  {row}")

    conn.close()
    print("\nDone.")


if __name__ == "__main__":
    main()
