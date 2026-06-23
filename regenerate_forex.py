"""Regenerate FOREX CSV/XML with constraint-compliant rows."""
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
    generate_forex_rows,
    stamp_import_source,
    write_csv,
    write_xml,
)


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    col_forex, forex, product = generate_forex_rows(cur)
    conn.close()

    stamp_import_source(forex, col_forex)

    csv_path = OUTPUT_DIR / "FOREX.csv"
    xml_path = OUTPUT_DIR / "FOREX.xml"
    write_csv(csv_path, col_forex, forex)
    write_xml(xml_path, "FOREX", col_forex, forex)

    manifest = {
        "context_id": CONTEXT_ID,
        "book_code": BOOK_CODE,
        "import_source": IMPORT_SOURCE,
        "reporting_date": REPORTING_DATE.isoformat(),
        "forex_rows": len(forex),
        "product": product,
        "files": {
            "FOREX": {"csv": str(csv_path), "xml": str(xml_path)},
        },
    }
    manifest_path = OUTPUT_DIR / "forex_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
