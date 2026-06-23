"""Load LOANDEPO and ACCOUNT CSV files into Oracle context 92382."""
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
            row = {columns[i]: parse_value(line[i]) if i < len(line) else None for i in range(len(columns))}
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
                        ref = row.get("CONTRACT_REFERENCE") or row.get("ACCOUNT_REFERENCE")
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

    # Remove prior partial CDC load if any.
    cur.execute("DELETE FROM LOANDEPO WHERE CONTRACT_REFERENCE LIKE 'CDC_%'")
    cur.execute("DELETE FROM ACCOUNT WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'")
    conn.commit()

    results = []
    for table in ("LOANDEPO", "ACCOUNT"):
        csv_path = DATA_DIR / f"{table}.csv"
        columns, rows = read_csv_rows(csv_path)
        print(f"Loading {table}: {len(rows)} rows from {csv_path}")
        results.append(load_table(cur, table, columns, rows))

    for table in ("LOANDEPO", "ACCOUNT"):
        if table == "LOANDEPO":
            cur.execute("SELECT COUNT(*) FROM LOANDEPO WHERE CONTRACT_REFERENCE LIKE 'CDC_%'")
        else:
            cur.execute("SELECT COUNT(*) FROM ACCOUNT WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'")
        count = cur.fetchone()[0]
        results.append({"table": table, "verified_cdc_rows": count})

    conn.close()
    summary_path = DATA_DIR / "load_summary.json"
    summary_path.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print(json.dumps(results, indent=2, default=str))


if __name__ == "__main__":
    main()
