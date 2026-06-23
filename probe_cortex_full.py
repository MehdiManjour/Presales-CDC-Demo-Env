"""Extract full Cortex COA configuration."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
OUT = Path(r"C:\Users\MehdiManjour\cdc-contract-db\data\coa_mapping")
CORTEX_ID = 8657457196564251


def connect():
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    o = cfg["oracle"]
    return oracledb.connect(
        user=o["username"], password=o["password"],
        host=o["host"], port=o["port"], service_name=o["service_name"],
    )


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92375])

    cur.execute(
        """
        SELECT coa_node_name FROM account_set_item
        WHERE account_set_id = :id
        ORDER BY coa_node_name
        """,
        {"id": CORTEX_ID},
    )
    cortex_nodes = [r[0] for r in cur.fetchall()]
    print(f"Cortex ACCOUNT_SET_ITEM: {len(cortex_nodes)} nodes")

    cur.execute(
        """
        SELECT coa_account_name, run_order, is_valid, sql_expression
        FROM account_contract_def
        ORDER BY run_order, coa_account_name
        """
    )
    all_defs = []
    for name, order, valid, sql in cur.fetchall():
        all_defs.append({
            "coa_account_name": name,
            "run_order": order,
            "is_valid": valid,
            "sql_expression": sql,
            "in_cortex_set": name in cortex_nodes,
        })
    print(f"ACCOUNT_CONTRACT_DEF total: {len(all_defs)}")
    print(f"Defs in Cortex set: {sum(1 for d in all_defs if d['in_cortex_set'])}")

    # Sample SQL expressions for Cortex nodes
    cortex_defs = [d for d in all_defs if d["in_cortex_set"]]
    for d in cortex_defs[:15]:
        print(f"\n[{d['coa_account_name']}] order={d['run_order']}")
        print(d["sql_expression"][:500] if d["sql_expression"] else "")

    # Tables referenced in SQL
    tables = set()
    for d in all_defs:
        sql = (d["sql_expression"] or "").upper()
        for t in [
            "LOANDEPO", "ACCOUNT", "SECURITY_POSITIONS", "REPO",
            "SWAP", "OPTIONS", "FUTURE", "FOREX", "SECURITY",
        ]:
            if t in sql:
                tables.add(t)
    print("\nTables in contract_def SQL:", sorted(tables))

    # ACCOUNT_CONTRACT samples per COA for Cortex nodes
    cur.execute(
        """
        SELECT ac.coa_account_name, ac.table_name, COUNT(*)
        FROM account_contract ac
        WHERE ac.coa_account_name IN (
            SELECT coa_node_name FROM account_set_item WHERE account_set_id = :id
        )
        GROUP BY ac.coa_account_name, ac.table_name
        ORDER BY ac.coa_account_name, ac.table_name
        """,
        {"id": CORTEX_ID},
    )
    contract_by_coa = cur.fetchall()
    print(f"\nACCOUNT_CONTRACT rows for Cortex COA nodes: {len(contract_by_coa)} groups")
    for row in contract_by_coa[:25]:
        print(row)

    # Export
    (OUT / "cortex_account_set_items.json").write_text(
        json.dumps(cortex_nodes, indent=2), encoding="utf-8"
    )
    (OUT / "cortex_account_contract_def.json").write_text(
        json.dumps(cortex_defs, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (OUT / "all_account_contract_def.json").write_text(
        json.dumps(all_defs, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # CDC data keys for proposal
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
    cdc_products = []
    queries = [
        ("LOANDEPO", "contract_type", "CONTRACT_REFERENCE", "nominal"),
        ("ACCOUNT", "account_type", "ACCOUNT_REFERENCE", "balance"),
        ("REPO", "contract_type", "CONTRACT_REFERENCE", "cash_nominal"),
        ("SWAP", "swap_type", "CONTRACT_REFERENCE", "pay_nominal"),
        ("OPTIONS", "contract_type", "CONTRACT_REFERENCE", "nominal_position"),
        ("FUTURE", "contract_type", "CONTRACT_REFERENCE", "nominal_position"),
        ("FOREX", "contract_type", "CONTRACT_REFERENCE", "purchase_ccy_nominal"),
    ]
    for table, type_col, ref_col, amt in queries:
        cur.execute(
            f"""
            SELECT '{table}', {type_col}, COUNT(*), ROUND(SUM(ABS({amt})),2)
            FROM {table} WHERE {ref_col} LIKE 'CDC_%'
            GROUP BY {type_col}
            """
        )
        for r in cur.fetchall():
            cdc_products.append({
                "table_name": r[0], "contract_type": r[1],
                "count": r[2], "amount": float(r[3]),
            })
    cur.execute(
        """
        SELECT 'SECURITY_POSITIONS', s.security_family, sp.long_short,
               COUNT(*), ROUND(SUM(sp.nominal),2)
        FROM security_positions sp
        JOIN security s ON s.security_reference = sp.security_reference
        WHERE sp.contract_reference LIKE 'CDC_%'
        GROUP BY s.security_family, sp.long_short
        """
    )
    for r in cur.fetchall():
        cdc_products.append({
            "table_name": r[0], "security_family": r[1], "long_short": r[2],
            "count": r[3], "amount": float(r[4]),
        })

    (OUT / "cdc_product_keys.json").write_text(
        json.dumps(cdc_products, indent=2), encoding="utf-8"
    )
    print(f"\nExported to {OUT}")
    conn.close()


if __name__ == "__main__":
    main()
