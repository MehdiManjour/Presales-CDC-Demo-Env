"""Probe CDC contract fields for COA SQL matching + ACCOUNT_CONTRACT samples."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")


def connect():
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    o = cfg["oracle"]
    return oracledb.connect(
        user=o["username"], password=o["password"],
        host=o["host"], port=o["port"], service_name=o["service_name"],
    )


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

    print("=== CDC field samples ===")
    cur.execute(
        """
        SELECT contract_type, dim1, dim2, dim3, dim4, dim9, attribute_9, COUNT(*)
        FROM loandepo WHERE contract_reference LIKE 'CDC_%'
        GROUP BY contract_type, dim1, dim2, dim3, dim4, dim9, attribute_9
        """
    )
    print("LOANDEPO:", cur.fetchall())

    cur.execute(
        """
        SELECT account_type, dim9, attribute_9, COUNT(*)
        FROM account WHERE account_reference LIKE 'CDC_%'
        GROUP BY account_type, dim9, attribute_9
        """
    )
    print("ACCOUNT:", cur.fetchall())

    cur.execute(
        """
        SELECT sp.contract_type, s.security_family, sp.long_short,
               sp.dim1, sp.dim2, sp.dim4, COUNT(*)
        FROM security_positions sp
        JOIN security s ON s.security_reference = sp.security_reference
        WHERE sp.contract_reference LIKE 'CDC_%'
        GROUP BY sp.contract_type, s.security_family, sp.long_short, sp.dim1, sp.dim2, sp.dim4
        """
    )
    print("SECURITY_POSITIONS:", cur.fetchall())

    cur.execute(
        """
        SELECT contract_type, repo_type, dim1, attribute_1, COUNT(*)
        FROM repo WHERE contract_reference LIKE 'CDC_%'
        GROUP BY contract_type, repo_type, dim1, attribute_1
        """
    )
    print("REPO:", cur.fetchall())

    cur.execute(
        """
        SELECT swap_type, contract_type, dim1, COUNT(*)
        FROM swap WHERE contract_reference LIKE 'CDC_%'
        GROUP BY swap_type, contract_type, dim1
        """
    )
    print("SWAP:", cur.fetchall())

    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92375])
    cur.execute("SELECT COUNT(*) FROM account_contract")
    print(f"\nACCOUNT_CONTRACT total 92375: {cur.fetchone()[0]}")

    cur.execute(
        """
        SELECT table_name, coa_account_name, COUNT(*)
        FROM account_contract
        GROUP BY table_name, coa_account_name
        ORDER BY COUNT(*) DESC
        FETCH FIRST 25 ROWS ONLY
        """
    )
    print("Top ACCOUNT_CONTRACT groups:")
    for row in cur.fetchall():
        print(row)

    cur.execute(
        """
        SELECT table_name, contract_ref, coa_account_name, import_source
        FROM account_contract
        FETCH FIRST 10 ROWS ONLY
        """
    )
    print("\nACCOUNT_CONTRACT samples:")
    for row in cur.fetchall():
        print(row)

    # Smaller test set example
    cur.execute(
        """
        SELECT account_set_name, account_set_id, description
        FROM account_set WHERE account_set_name LIKE 'tc%'
        ORDER BY account_set_name
        FETCH FIRST 5 ROWS ONLY
        """
    )
    print("\nTest account sets:")
    for row in cur.fetchall():
        print(row)
        set_id = row[1]
        cur.execute(
            "SELECT coa_node_name FROM account_set_item WHERE account_set_id = :id",
            {"id": set_id},
        )
        nodes = [r[0] for r in cur.fetchall()]
        print(f"  nodes ({len(nodes)}): {nodes[:10]}...")

    conn.close()


if __name__ == "__main__":
    main()
