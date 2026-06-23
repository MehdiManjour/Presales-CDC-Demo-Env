"""Deep probe GL reconciliation / chart of accounts mapping."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")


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


def cols(cur, table: str) -> list[str]:
    cur.execute(
        """
        SELECT column_name FROM user_tab_columns
        WHERE table_name = :t ORDER BY column_id
        """,
        {"t": table.upper()},
    )
    return [r[0] for r in cur.fetchall()]


def sample(cur, table: str, n=5):
    try:
        cur.execute(f"SELECT * FROM {table} WHERE ROWNUM <= {n}")
        desc = [d[0] for d in cur.description]
        rows = cur.fetchall()
        return desc, rows
    except oracledb.Error as e:
        return None, str(e)


def main():
    conn = connect()
    cur = conn.cursor()

    tables = [
        "GL_REC_MAPPING",
        "GL_REC_MAPPING_DIM",
        "GL_REC_SET",
        "GL_REC_SET_TABLES",
        "GL_ACCOUNT",
        "GL_BS_STRUCTURE",
        "GL_BOOK_TYPE",
        "GL_STRATEGY",
        "GL_REC_BALANCE_SHEET",
        "GL_POST_CONTRACT",
    ]
    for t in tables:
        c = cols(cur, t)
        print(f"\n{t} ({len(c)} cols): {', '.join(c[:15])}{'...' if len(c)>15 else ''}")

    for ctx in (92375, 92382):
        print(f"\n{'='*60}\nCONTEXT {ctx}\n{'='*60}")
        cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [ctx])
        for t in ("GL_REC_MAPPING", "GL_REC_SET", "GL_REC_SET_TABLES", "GL_BS_STRUCTURE", "GL_ACCOUNT"):
            cur.execute(f"SELECT COUNT(*) FROM {t}")
            print(f"{t}: {cur.fetchone()[0]}")

        cur.execute(
            """
            SELECT mapping_code, table_name, COUNT(*)
            FROM GL_REC_MAPPING
            GROUP BY mapping_code, table_name
            ORDER BY mapping_code, table_name
            """
        )
        print("\nGL_REC_MAPPING by code/table:")
        for row in cur.fetchall():
            print(f"  {row}")

        cur.execute("SELECT * FROM GL_REC_SET")
        print("\nGL_REC_SET:")
        desc = [d[0] for d in cur.description]
        for row in cur.fetchall():
            print(dict(zip(desc, row)))

        cur.execute("SELECT * FROM GL_REC_SET_TABLES")
        print("\nGL_REC_SET_TABLES:")
        desc = [d[0] for d in cur.description]
        for row in cur.fetchall():
            print(dict(zip(desc, row)))

        cur.execute(
            """
            SELECT mapping_code, table_name, product_gl_criteria, gl_account_code, COUNT(*)
            FROM GL_REC_MAPPING
            GROUP BY mapping_code, table_name, product_gl_criteria, gl_account_code
            ORDER BY mapping_code, table_name, product_gl_criteria
            FETCH FIRST 30 ROWS ONLY
            """
        )
        print("\nGL_REC_MAPPING sample groups:")
        for row in cur.fetchall():
            print(row)

    conn.close()


if __name__ == "__main__":
    main()
