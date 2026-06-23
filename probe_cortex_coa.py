"""Deep probe Cortex COA: ACCOUNT_SET, ACCOUNT_SET_ITEM, ACCOUNT_CONTRACT_DEF, ACCOUNT_CONTRACT."""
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

    for table in ("ACCOUNT_SET_ITEM", "ACCOUNT_CONTRACT_DEF", "ACCOUNT_CONTRACT"):
        print(f"\n=== {table} columns ===")
        cur.execute(
            """
            SELECT column_name FROM user_tab_columns
            WHERE table_name = :t ORDER BY column_id
            """,
            {"t": table},
        )
        print([r[0] for r in cur.fetchall()])

    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92375])

    cur.execute("SELECT * FROM account_set ORDER BY account_set_name")
    desc = [d[0] for d in cur.description]
    print("\n=== ALL ACCOUNT_SET (92375) ===")
    cortex_id = None
    for row in cur.fetchall():
        d = dict(zip(desc, row))
        print(d)
        if d.get("ACCOUNT_SET_NAME") == "Cortex":
            cortex_id = d["ACCOUNT_SET_ID"]

    print(f"\nCortex ACCOUNT_SET_ID = {cortex_id}")

    if cortex_id:
        cur.execute(
            """
            SELECT * FROM account_set_item
            WHERE account_set_id = :id
            ORDER BY run_order, coa_account_name
            FETCH FIRST 50 ROWS ONLY
            """,
            {"id": cortex_id},
        )
        desc = [d[0] for d in cur.description]
        print(f"\nACCOUNT_SET_ITEM for Cortex (first 50 of ...):")
        cur2 = conn.cursor()
        cur2.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92375])
        cur2.execute(
            "SELECT COUNT(*) FROM account_set_item WHERE account_set_id = :id",
            {"id": cortex_id},
        )
        print(f"Total items: {cur2.fetchone()[0]}")
        for row in cur.fetchall():
            print(dict(zip(desc, row)))

    cur.execute(
        """
        SELECT coa_account_name, run_order, is_valid,
               SUBSTR(sql_expression, 1, 200) AS sql_preview
        FROM account_contract_def
        ORDER BY run_order, coa_account_name
        FETCH FIRST 40 ROWS ONLY
        """
    )
    print("\n=== ACCOUNT_CONTRACT_DEF sample (92375) ===")
    for row in cur.fetchall():
        print(row)

    cur.execute("SELECT COUNT(*) FROM account_contract_def")
    print(f"Total ACCOUNT_CONTRACT_DEF: {cur.fetchone()[0]}")

    cur.execute(
        """
        SELECT table_name, COUNT(*), COUNT(DISTINCT coa_account_name)
        FROM account_contract
        GROUP BY table_name ORDER BY table_name
        """
    )
    print("\n=== ACCOUNT_CONTRACT by table (92375) ===")
    for row in cur.fetchall():
        print(row)

    cur.execute(
        """
        SELECT table_name, contract_ref, coa_account_name, import_source
        FROM account_contract
        ORDER BY table_name, contract_ref
        FETCH FIRST 30 ROWS ONLY
        """
    )
    print("\nACCOUNT_CONTRACT samples:")
    for row in cur.fetchall():
        print(row)

    # Link between set_item and contract_def
    cur.execute(
        """
        SELECT COUNT(*)
        FROM account_set_item si
        JOIN account_contract_def cd ON cd.coa_account_name = si.coa_account_name
        WHERE si.account_set_id = :id
        """,
        {"id": cortex_id},
    )
    print(f"\nSet items with matching contract_def: {cur.fetchone()[0]}")

    # CDC contracts in 92382
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
    print("\n=== CDC contracts without ACCOUNT_CONTRACT (92382) ===")
    for table, ref_col in [
        ("LOANDEPO", "CONTRACT_REFERENCE"),
        ("ACCOUNT", "ACCOUNT_REFERENCE"),
        ("SECURITY_POSITIONS", "CONTRACT_REFERENCE"),
        ("REPO", "CONTRACT_REFERENCE"),
        ("SWAP", "CONTRACT_REFERENCE"),
        ("OPTIONS", "CONTRACT_REFERENCE"),
        ("FUTURE", "CONTRACT_REFERENCE"),
        ("FOREX", "CONTRACT_REFERENCE"),
    ]:
        cur.execute(
            f"""
            SELECT COUNT(*) FROM {table} t
            WHERE t.{ref_col} LIKE 'CDC_%'
              AND NOT EXISTS (
                SELECT 1 FROM account_contract ac
                WHERE ac.table_name = '{table}'
                  AND ac.contract_ref = t.{ref_col}
              )
            """
        )
        missing = cur.fetchone()[0]
        cur.execute(
            f"SELECT COUNT(*) FROM {table} WHERE {ref_col} LIKE 'CDC_%'"
        )
        total = cur.fetchone()[0]
        print(f"  {table}: {missing}/{total} without ACCOUNT_CONTRACT mapping")

    conn.close()


if __name__ == "__main__":
    main()
