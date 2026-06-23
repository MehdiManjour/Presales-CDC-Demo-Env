"""Probe index-related contracts and COA mappings in CDC and Cortex."""
import json
from pathlib import Path
import oracledb

cfg = json.loads(Path(r"C:\Tools\rfo-mcp-0.6\config.json").read_text())
o = cfg["oracle"]
conn = oracledb.connect(
    user=o["username"], password=o["password"],
    host=o["host"], port=o["port"], service_name=o["service_name"],
)
cur = conn.cursor()

for ctx in [92382, 92375]:
    print(f"\n{'='*60}\nCONTEXT {ctx}\n{'='*60}")
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [ctx])

    # Tables that might hold index products
    cur.execute(
        """
        SELECT table_name FROM user_tables
        WHERE UPPER(table_name) LIKE '%INDEX%'
           OR UPPER(table_name) LIKE '%INDICE%'
        ORDER BY 1
        """
    )
    idx_tables = [r[0] for r in cur.fetchall()]
    print("Index-like tables:", idx_tables)

    for t in idx_tables:
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        print(f"  {t}: {cur.fetchone()[0]} rows")

    # COA defs with INDEX
    cur.execute(
        """
        SELECT coa_account_name, run_order, sql_expression
        FROM account_contract_def
        WHERE UPPER(coa_account_name) LIKE '%INDEX%'
           OR UPPER(coa_account_name) LIKE '%INDICE%'
           OR UPPER(sql_expression) LIKE '%INDEX%'
        ORDER BY run_order
        """
    )
    defs = cur.fetchall()
    print(f"\nACCOUNT_CONTRACT_DEF index rules: {len(defs)}")
    for d in defs[:30]:
        print(" ", d)

    # COA_NODE index nodes
    cur.execute(
        """
        SELECT coa_node_name, coa_parent_node_name
        FROM coa_node
        WHERE UPPER(coa_node_name) LIKE '%INDEX%'
           OR UPPER(coa_node_name) LIKE '%INDICE%'
        ORDER BY 1
        """
    )
    nodes = cur.fetchall()
    print(f"\nCOA_NODE index nodes: {len(nodes)}")
    for n in nodes:
        print(" ", n)

    # ACCOUNT_CONTRACT index mappings
    cur.execute(
        """
        SELECT table_name, coa_account_name, COUNT(*)
        FROM account_contract
        WHERE UPPER(coa_account_name) LIKE '%INDEX%'
           OR UPPER(coa_account_name) LIKE '%INDICE%'
        GROUP BY table_name, coa_account_name
        ORDER BY COUNT(*) DESC
        """
    )
    ac = cur.fetchall()
    print(f"\nACCOUNT_CONTRACT index mappings: {len(ac)}")
    for r in ac[:20]:
        print(" ", r)

if 92382:
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
    pk = "S00000000142"
    # Check all product tables for index contract types
    for table, type_col in [
        ("future", "contract_type"),
        ("options", "contract_type"),
        ("swap", "contract_type"),
        ("forex", "contract_type"),
        ("security_positions", "contract_type"),
        ("loandepo", "contract_type"),
    ]:
        try:
            cur.execute(
                f"""
                SELECT {type_col}, COUNT(*)
                FROM {table}
                WHERE partition_key = :pk
                  AND (UPPER({type_col}) LIKE '%INDEX%'
                       OR UPPER(contract_reference) LIKE '%INDEX%'
                       OR UPPER(contract_reference) LIKE '%IND%')
                GROUP BY {type_col}
                """,
                {"pk": pk},
            )
            rows = cur.fetchall()
            if rows:
                print(f"\nCDC {table} index-like:", rows)
        except Exception as e:
            print(f"CDC {table} error:", e)

    # Future/options underlying / product fields
    for table in ["future", "options", "swap"]:
        cur.execute(f"SELECT column_name FROM user_tab_columns WHERE table_name = UPPER(:t) ORDER BY column_id", {"t": table})
        cols = [r[0] for r in cur.fetchall()]
        index_cols = [c for c in cols if "INDEX" in c.upper() or "UNDER" in c.upper() or "PRODUCT" in c.upper()]
        print(f"\n{table} relevant cols:", index_cols)
        if index_cols:
            sel = ", ".join(index_cols[:8])
            cur.execute(
                f"SELECT {sel}, COUNT(*) FROM {table} WHERE partition_key = :pk GROUP BY {sel} ORDER BY COUNT(*) DESC FETCH FIRST 15 ROWS ONLY",
                {"pk": pk},
            )
            for r in cur.fetchall():
                print(" ", r)

conn.close()
