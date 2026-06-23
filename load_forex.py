"""Load FOREX CSV into Oracle context 92382."""
from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
DATA_DIR = Path(r"C:\Users\MehdiManjour\cdc-contract-db\data")
CONTEXT_ID = 92382
BATCH_SIZE = 500
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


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


def parse_value(raw: str):
    if raw is None or raw == "":
        return None
    if DATE_RE.match(raw):
        return datetime.strptime(raw, "%Y-%m-%d")
    try:
        if "." in raw or "e" in raw.lower():
            return float(raw)
        return int(raw)
    except ValueError:
        return raw


def read_csv_rows(path: Path) -> tuple[list[str], list[dict]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, delimiter=";")
        columns = next(reader)
        rows = []
        for line in reader:
            row = {
                columns[i]: parse_value(line[i]) if i < len(line) else None
                for i in range(len(columns))
            }
            rows.append(row)
    return columns, rows


def set_triggers(cur, table: str, enable: bool) -> None:
    action = "ENABLE" if enable else "DISABLE"
    cur.execute(f"ALTER TABLE {table} {action} ALL TRIGGERS")


def load_table(cur, table: str, columns: list[str], rows: list[dict]) -> dict:
    col_list = ", ".join(columns)
    bind_list = ", ".join(f":{c}" for c in columns)
    sql = f"INSERT INTO {table} ({col_list}) VALUES ({bind_list})"

    inserted = 0
    errors: list[str] = []
    set_triggers(cur, table, False)
    try:
        for start in range(0, len(rows), BATCH_SIZE):
            batch = rows[start : start + BATCH_SIZE]
            try:
                cur.executemany(sql, batch)
                inserted += len(batch)
            except oracledb.Error:
                for idx, row in enumerate(batch):
                    try:
                        cur.execute(sql, row)
                        inserted += 1
                    except oracledb.Error as row_exc:
                        ref = row.get("CONTRACT_REFERENCE")
                        errors.append(f"row {start + idx + 1} ({ref}): {row_exc}")
                        if len(errors) >= 50:
                            break
            if len(errors) >= 50:
                break
        cur.connection.commit()
    finally:
        set_triggers(cur, table, True)

    return {"table": table, "inserted": inserted, "total": len(rows), "errors": errors[:20]}


def ensure_import_source(cur) -> None:
    cur.execute("SELECT COUNT(*) FROM IMPORT_SOURCE WHERE CODE = 'DB_IMPORT'")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO IMPORT_SOURCE (CODE, DESCRIPTION) VALUES ('DB_IMPORT', 'DB_IMPORT')"
        )
        cur.connection.commit()


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])
    ensure_import_source(cur)

    cur.execute("DELETE FROM FOREX WHERE CONTRACT_REFERENCE LIKE 'CDC_%'")
    conn.commit()

    csv_path = DATA_DIR / "FOREX.csv"
    columns, rows = read_csv_rows(csv_path)
    print(f"Loading FOREX: {len(rows)} rows from {csv_path}")
    result = load_table(cur, "FOREX", columns, rows)

    cur.execute("SELECT COUNT(*) FROM FOREX WHERE CONTRACT_REFERENCE LIKE 'CDC_%'")
    verified = cur.fetchone()[0]
    result["verified_cdc_rows"] = verified

    cur.execute(
        """
        SELECT IS_SPOT, COUNT(*), SUM(PURCHASE_CCY_NOMINAL)
        FROM FOREX WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
        GROUP BY IS_SPOT ORDER BY IS_SPOT
        """
    )
    result["breakdown"] = [
        {"is_spot": r[0], "count": r[1], "purchase_eur": float(r[2] or 0)}
        for r in cur.fetchall()
    ]

    conn.close()
    summary_path = DATA_DIR / "forex_load_summary.json"
    summary_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
