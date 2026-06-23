"""Generate XML/CSV templates from RFO TABLE_COLUMNS for CDC contract database."""
from __future__ import annotations

import csv
import json
import os
import xml.etree.ElementTree as ET
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from xml.dom import minidom

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
OUTPUT_DIR = Path(r"C:\Users\MehdiManjour\cdc-contract-db\data")
CONTEXT_ID = 92382
BOOK_CODE = "MM_DB1"

TABLES = [
    "SECURITY",
    "SECURITY_POSITIONS",
    "LOANDEPO",
    "ACCOUNT",
    "REPO",
    "OPTIONS",
    "SWAP",
    "FUTURE",
    "FOREX",
]

# Sample selectors per table to pull representative example rows from context.
SAMPLE_QUERIES = {
    "SECURITY": """
        SELECT * FROM (
            SELECT s.*, ROW_NUMBER() OVER (PARTITION BY s.SECURITY_FAMILY ORDER BY s.SECURITY_REFERENCE) rn
            FROM SECURITY s
            WHERE s.SECURITY_FAMILY IN ('E','F','B','I')
        ) WHERE rn <= 2
    """,
    "SECURITY_POSITIONS": """
        SELECT sp.* FROM SECURITY_POSITIONS sp
        WHERE EXISTS (
                SELECT 1 FROM SECURITY s
                WHERE s.SECURITY_REFERENCE = sp.SECURITY_REFERENCE
                  AND s.SECURITY_FAMILY IN ('E','F','B')
           )
        FETCH FIRST 5 ROWS ONLY
    """,
    "LOANDEPO": """
        SELECT * FROM LOANDEPO
        WHERE MATURITY_DATE < (SELECT REPORTING_DATE FROM CONTEXTS WHERE CONTEXT_ID = :ctx)
        FETCH FIRST 5 ROWS ONLY
    """,
    "ACCOUNT": "SELECT * FROM ACCOUNT FETCH FIRST 5 ROWS ONLY",
    "REPO": """
        SELECT r.* FROM REPO r
        WHERE EXISTS (SELECT 1 FROM SECURITY s WHERE s.SECURITY_REFERENCE = r.SECURITY_REFERENCE)
        FETCH FIRST 5 ROWS ONLY
    """,
    "OPTIONS": """
        SELECT * FROM OPTIONS
        FETCH FIRST 5 ROWS ONLY
    """,
    "SWAP": "SELECT * FROM SWAP FETCH FIRST 5 ROWS ONLY",
    "FUTURE": "SELECT * FROM FUTURE FETCH FIRST 5 ROWS ONLY",
    "FOREX": "SELECT * FROM FOREX FETCH FIRST 5 ROWS ONLY",
}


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


def fetch_columns(cur, table_name: str) -> list[dict]:
    cur.execute(
        """
        SELECT COLUMN_NAME, DATA_TYPE, NULLABLE, COLUMN_ID, COLUMN_DESC, DEFAULT_VALUE
        FROM TABLE_COLUMNS
        WHERE TABLE_NAME = :table_name
        ORDER BY COLUMN_ID
        """,
        {"table_name": table_name},
    )
    cols = []
    for row in cur.fetchall():
        cols.append(
            {
                "column_name": row[0],
                "data_type": row[1],
                "nullable": row[2],
                "column_id": row[3],
                "description": row[4] or "",
                "default_value": row[5],
            }
        )
    return cols


def fetch_constraints(cur, table_name: str) -> list[dict]:
    cur.execute(
        """
        SELECT CONSTRAINT_ID, CONSTRAINT_NAME, CONSTRAINT_TYPE, SOURCE,
               PARENT_TABLE_NAME, CHILD_COLUMNS, PARENT_COLUMNS
        FROM TABLE_CONSTRAINTS
        WHERE TABLE_NAME = :table_name
        ORDER BY CONSTRAINT_TYPE, CONSTRAINT_NAME
        """,
        {"table_name": table_name},
    )
    rows = []
    for row in cur.fetchall():
        rows.append(
            {
                "constraint_id": row[0],
                "constraint_name": row[1],
                "constraint_type": row[2],
                "source": row[3],
                "parent_table_name": row[4],
                "child_columns": row[5],
                "parent_columns": row[6],
            }
        )
    return rows


def serialize_value(value):
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, Decimal):
        return format(value, "f")
    return str(value)


def fetch_sample_rows(cur, table_name: str) -> tuple[list[str], list[tuple]]:
    query = SAMPLE_QUERIES[table_name]
    params = {}
    if ":book" in query:
        params["book"] = BOOK_CODE
    if ":ctx" in query:
        params["ctx"] = CONTEXT_ID
    cur.execute(query, params)
    col_names = [d[0] for d in cur.description]
    rows = cur.fetchall()
    return col_names, rows


def write_csv(path: Path, columns: list[str], rows: list[list[str]]):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(columns)
        for row in rows:
            writer.writerow(row)


def write_xml(path: Path, table_name: str, columns: list[str], rows: list[list[str]]):
    root = ET.Element(
        "FERMAT_IMPORT",
        {
            "context_id": str(CONTEXT_ID),
            "book_code": BOOK_CODE,
            "table": table_name,
        },
    )
    meta = ET.SubElement(root, "METADATA")
    ET.SubElement(meta, "CONTEXT_ID").text = str(CONTEXT_ID)
    ET.SubElement(meta, "BOOK_CODE").text = BOOK_CODE
    ET.SubElement(meta, "TABLE_NAME").text = table_name
    ET.SubElement(meta, "COLUMN_COUNT").text = str(len(columns))

    table_el = ET.SubElement(root, "TABLE", {"NAME": table_name})
    for row in rows:
        row_el = ET.SubElement(table_el, "ROW")
        for col, val in zip(columns, row):
            ET.SubElement(row_el, col).text = val if val != "" else None

    xml_bytes = ET.tostring(root, encoding="utf-8")
    pretty = minidom.parseString(xml_bytes).toprettyxml(indent="  ", encoding="utf-8")
    path.write_bytes(pretty)


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    summary = []
    for table in TABLES:
        print(f"Processing {table}...")
        columns_meta = fetch_columns(cur, table)
        constraints = fetch_constraints(cur, table)
        col_names = [c["column_name"] for c in columns_meta]

        sample_cols, sample_rows_raw = fetch_sample_rows(cur, table)
        serialized_rows = [
            [serialize_value(v) for v in row] for row in sample_rows_raw
        ]

        # Align sample rows to full column list when SELECT * ordering matches TABLE_COLUMNS order.
        # If sample query returns subset/order mismatch, map by name.
        aligned_rows = []
        for raw_row in sample_rows_raw:
            row_map = {sample_cols[i]: raw_row[i] for i in range(len(sample_cols))}
            if "BOOK_CODE" in row_map:
                row_map["BOOK_CODE"] = BOOK_CODE
            aligned_rows.append([serialize_value(row_map.get(c)) for c in col_names])

        # If no examples, emit one empty template row.
        if not aligned_rows:
            aligned_rows = [["" for _ in col_names]]

        csv_path = OUTPUT_DIR / f"{table}.csv"
        xml_path = OUTPUT_DIR / f"{table}.xml"
        meta_path = OUTPUT_DIR / f"{table}_metadata.json"

        write_csv(csv_path, col_names, aligned_rows)
        write_xml(xml_path, table, col_names, aligned_rows)

        meta_path.write_text(
            json.dumps(
                {
                    "table_name": table,
                    "context_id": CONTEXT_ID,
                    "book_code": BOOK_CODE,
                    "columns": columns_meta,
                    "constraints": constraints,
                    "sample_row_count": len(aligned_rows),
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        summary.append(
            {
                "table": table,
                "columns": len(col_names),
                "constraints": len(constraints),
                "sample_rows": len(aligned_rows),
                "csv": str(csv_path),
                "xml": str(xml_path),
            }
        )

    (OUTPUT_DIR / "manifest.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    conn.close()
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
