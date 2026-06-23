"""Extract GL_REC_MAPPING from 92375 and CDC data dimensions from 92382."""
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


def main():
    conn = connect()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT column_name FROM user_tab_columns
        WHERE table_name = 'GL_REC_MAPPING' ORDER BY column_id
        """
    )
    mapping_cols = [r[0] for r in cur.fetchall()]
    print("GL_REC_MAPPING columns:", mapping_cols)

    for ctx in (92375, 92382):
        cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [ctx])
        print(f"\n=== CONTEXT {ctx} ===")

        cur.execute(
            """
            SELECT input_table, COUNT(*)
            FROM gl_rec_mapping
            GROUP BY input_table ORDER BY input_table
            """
        )
        print("Mappings by INPUT_TABLE:")
        for row in cur.fetchall():
            print(f"  {row[0]}: {row[1]}")

        cur.execute("SELECT id, code, description FROM gl_rec_set ORDER BY id")
        print("\nGL_REC_SET:")
        for row in cur.fetchall():
            print(row)

        cur.execute(
            """
            SELECT set_id, source_table FROM gl_rec_set_tables ORDER BY set_id, source_table
            """
        )
        print("\nGL_REC_SET_TABLES:")
        for row in cur.fetchall():
            print(row)

        cur.execute(
            """
            SELECT gaap_code, input_table, dimension_1, dimension_2, dimension_3,
                   dimension_4, dimension_5, gl_account_code, amount_type
            FROM gl_rec_mapping
            ORDER BY input_table, dimension_1, dimension_2, dimension_3
            FETCH FIRST 40 ROWS ONLY
            """
        )
        print("\nSample GL_REC_MAPPING rows:")
        for row in cur.fetchall():
            print(row)

    # CDC data dimensions used in contracts (92382)
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
    print("\n=== CDC 92382 — valeurs distinctes pour mapping ===")

    probes = [
        ("LOANDEPO", "contract_type", "profile", "product_gl_criteria", "family"),
        ("ACCOUNT", "account_type", "profile", "product_gl_criteria", "family"),
        ("SECURITY_POSITIONS", "long_short", "profile", "product_gl_criteria", "family"),
        ("REPO", "repo_type", "contract_type", "product_gl_criteria", "family"),
        ("SWAP", "swap_type", "contract_type", "product_gl_criteria", "family"),
        ("OPTIONS", "contract_type", "product_gl_criteria", "family", None),
        ("FUTURE", "contract_type", "product_gl_criteria", "family", None),
        ("FOREX", "contract_type", "product_gl_criteria", "family", None),
    ]
    for table, *dims in probes:
        dim_cols = [d for d in dims if d]
        sel = ", ".join(f"{d}, COUNT(*)" for d in dim_cols)
        grp = ", ".join(dim_cols)
        ref_col = "CONTRACT_REFERENCE" if table != "ACCOUNT" else "ACCOUNT_REFERENCE"
        try:
            cur.execute(
                f"""
                SELECT {sel}
                FROM {table}
                WHERE {ref_col} LIKE 'CDC_%'
                GROUP BY {grp}
                ORDER BY {grp}
                """
            )
            rows = cur.fetchall()
            print(f"\n{table} ({len(rows)} groups):")
            for row in rows[:20]:
                print(f"  {row}")
        except oracledb.Error as e:
            print(f"\n{table}: ERROR {e}")

    # PROFILE / PRODUCT_GL_CRITERIA on loandepo/account
    for table, type_col, ref in [
        ("LOANDEPO", "CONTRACT_TYPE", "CONTRACT_REFERENCE"),
        ("ACCOUNT", "ACCOUNT_TYPE", "ACCOUNT_REFERENCE"),
    ]:
        cur.execute(
            f"""
            SELECT {type_col}, profile, product_gl_criteria, family, COUNT(*)
            FROM {table}
            WHERE {ref} LIKE 'CDC_%'
            GROUP BY {type_col}, profile, product_gl_criteria, family
            ORDER BY {type_col}
            """
        )
        print(f"\n{table} mapping keys:")
        for row in cur.fetchall():
            print(f"  {row}")

    conn.close()


if __name__ == "__main__":
    main()
