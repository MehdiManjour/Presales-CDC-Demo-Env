"""Probe ATTRIBUTE_9 / GL mapping dimensions in 92375 vs 92382."""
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

    for ctx in (92375, 92382):
        cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [ctx])
        print(f"\n{'='*60}\nCONTEXT {ctx}\n{'='*60}")

        for table, type_col, ref in [
            ("LOANDEPO", "CONTRACT_TYPE", "CONTRACT_REFERENCE"),
            ("ACCOUNT", "ACCOUNT_TYPE", "ACCOUNT_REFERENCE"),
        ]:
            where = f"WHERE {ref} LIKE 'CDC_%'" if ctx == 92382 else "WHERE ROWNUM <= 50000"
            cur.execute(
                f"""
                SELECT {type_col}, attribute_9, profile, product_gl_criteria, dim20, COUNT(*)
                FROM {table}
                {where}
                GROUP BY {type_col}, attribute_9, profile, product_gl_criteria, dim20
                ORDER BY {type_col}, attribute_9
                FETCH FIRST 25 ROWS ONLY
                """
            )
            print(f"\n{table}:")
            for row in cur.fetchall():
                print(f"  {row}")

        cur.execute(
            """
            SELECT s.security_family, sp.long_short, sp.attribute_9, sp.profile,
                   sp.product_gl_criteria, sp.dim20, COUNT(*)
            FROM security_positions sp
            JOIN security s ON s.security_reference = sp.security_reference
            WHERE sp.contract_reference LIKE 'CDC_%' OR :ctx = 92375
            GROUP BY s.security_family, sp.long_short, sp.attribute_9, sp.profile,
                     sp.product_gl_criteria, sp.dim20
            ORDER BY s.security_family
            FETCH FIRST 20 ROWS ONLY
            """,
            {"ctx": ctx},
        )
        print("\nSECURITY_POSITIONS:")
        for row in cur.fetchall():
            print(f"  {row}")

    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92375])
    print("\n--- GL_REC_MAPPING LOANDEPO (92375) ---")
    cur.execute(
        """
        SELECT dimension_1, dimension_2, dimension_3, gl_account_code, gl_amount_type, COUNT(*)
        FROM gl_rec_mapping
        WHERE input_table = 'LOANDEPO'
        GROUP BY dimension_1, dimension_2, dimension_3, gl_account_code, gl_amount_type
        ORDER BY dimension_1, dimension_2
        FETCH FIRST 40 ROWS ONLY
        """
    )
    for row in cur.fetchall():
        print(row)

    cur.execute(
        """
        SELECT dimension_1, dimension_2, dimension_3, gl_account_code, gl_amount_type, COUNT(*)
        FROM gl_rec_mapping
        WHERE input_table = 'ACCOUNT'
        GROUP BY dimension_1, dimension_2, dimension_3, gl_account_code, gl_amount_type
        ORDER BY dimension_1
        FETCH FIRST 30 ROWS ONLY
        """
    )
    print("\n--- GL_REC_MAPPING ACCOUNT ---")
    for row in cur.fetchall():
        print(row)

    cur.execute(
        """
        SELECT dimension_1, dimension_2, dimension_3, gl_account_code, gl_amount_type
        FROM gl_rec_mapping
        WHERE input_table = 'SECURITY_POSITIONS'
        ORDER BY dimension_1, dimension_2
        """
    )
    print("\n--- GL_REC_MAPPING SECURITY_POSITIONS (all) ---")
    for row in cur.fetchall():
        print(row)

    cur.execute(
        """
        SELECT account_code, account_desc, account_type
        FROM gl_account
        WHERE account_code IN (
            SELECT DISTINCT gl_account_code FROM gl_rec_mapping
            WHERE input_table IN ('LOANDEPO','ACCOUNT','SECURITY_POSITIONS','REPO')
        )
        ORDER BY account_code
        FETCH FIRST 50 ROWS ONLY
        """
    )
    print("\n--- GL_ACCOUNT samples used in mapping ---")
    for row in cur.fetchall():
        print(row)

    conn.close()


if __name__ == "__main__":
    main()
