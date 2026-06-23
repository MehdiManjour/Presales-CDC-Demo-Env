"""Regenerate LOANDEPO and ACCOUNT as single CSV/XML files (no size split)."""
from __future__ import annotations

import json
from pathlib import Path

from populate_contracts import (
    BOOK_CODE,
    CONTEXT_ID,
    IMPORT_SOURCE,
    OUTPUT_DIR,
    REPORTING_DATE,
    connect,
    generate_loandepo_account_rows,
    stamp_import_source,
    write_csv,
    write_xml,
)


def remove_split_files(table: str, output_dir: Path) -> None:
    for pattern in (f"{table}_part*.csv", f"{table}_part*.xml"):
        for path in output_dir.glob(pattern):
            path.unlink()


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    col_ld, loandepos, col_acc, accounts, products = generate_loandepo_account_rows(cur)
    conn.close()

    stamp_import_source(loandepos, col_ld)
    stamp_import_source(accounts, col_acc)

    for table, cols, rows in (
        ("LOANDEPO", col_ld, loandepos),
        ("ACCOUNT", col_acc, accounts),
    ):
        remove_split_files(table, OUTPUT_DIR)
        csv_path = OUTPUT_DIR / f"{table}.csv"
        xml_path = OUTPUT_DIR / f"{table}.xml"
        write_csv(csv_path, cols, rows)
        write_xml(xml_path, table, cols, rows)
        print(f"Wrote {table}: {len(rows)} rows -> {csv_path} ({csv_path.stat().st_size} bytes)")
        print(f"Wrote {table}: {len(rows)} rows -> {xml_path} ({xml_path.stat().st_size} bytes)")

    manifest = {
        "context_id": CONTEXT_ID,
        "book_code": BOOK_CODE,
        "import_source": IMPORT_SOURCE,
        "reporting_date": REPORTING_DATE.isoformat(),
        "split": False,
        "loandepo_rows": len(loandepos),
        "account_rows": len(accounts),
        "products": products,
        "files": {
            "LOANDEPO": {
                "csv": str(OUTPUT_DIR / "LOANDEPO.csv"),
                "xml": str(OUTPUT_DIR / "LOANDEPO.xml"),
            },
            "ACCOUNT": {
                "csv": str(OUTPUT_DIR / "ACCOUNT.csv"),
                "xml": str(OUTPUT_DIR / "ACCOUNT.xml"),
            },
        },
    }
    manifest_path = OUTPUT_DIR / "loandepo_account_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    split_manifest = OUTPUT_DIR / "loandepo_account_split_manifest.json"
    if split_manifest.exists():
        split_manifest.unlink()

    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
