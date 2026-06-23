"""Explore chart of accounts / GL mapping tables in contexts 92375 and 92382."""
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


def open_ctx(cur, ctx_id: int):
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [ctx_id])


def main():
    conn = connect()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT table_name FROM user_tables
        WHERE table_name LIKE '%GL%'
        ORDER BY table_name
        """
    )
    print("GL tables:")
    for (t,) in cur.fetchall():
        print(f"  {t}")

    for ctx in (92375, 92382):
        print(f"\n=== Context {ctx} ===")
        open_ctx(cur, ctx)

        for table in (
            "GL_ACCOUNT",
            "GL_ACCOUNT_MAPPING",
            "GL_BOOK_TYPE",
            "GL_BOOK_TYPE_EAD",
            "GL_STRATEGY",
            "PRODUCT_GL_CRITERIA",
            "GL_CRITERIA",
            "GL_MAPPING",
            "CHART_OF_ACCOUNT",
            "CHART_OF_ACCOUNTS",
            "GL_CHART",
            "GL_CHART_OF_ACCOUNT",
            "GL_COA",
            "GL_COA_MAPPING",
            "ACCOUNT_GL_MAPPING",
            "GL_PRODUCT_MAPPING",
        ):
            try:
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                print(f"  {table}: {cur.fetchone()[0]} rows")
            except oracledb.Error:
                pass

    conn.close()


if __name__ == "__main__":
    main()
