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

for ctx in [92375, 92382]:
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [ctx])
    print(f"\n=== CONTEXT {ctx}: full COA_NODE under DERIVES ===")
    cur.execute(
        """
        SELECT coa_node_name, coa_parent_node_name, coa_node_desc
        FROM coa_node
        START WITH coa_node_name = 'DERIVES'
        CONNECT BY PRIOR coa_node_name = coa_parent_node_name
        ORDER SIBLINGS BY coa_node_name
        """
    )
    for r in cur.fetchall():
        print(r)

    print(f"\n=== CONTEXT {ctx}: SECURITY family I in ACCOUNT_CONTRACT ===")
    cur.execute(
        """
        SELECT ac.table_name, ac.coa_account_name, COUNT(*)
        FROM account_contract ac
        JOIN security s ON s.security_reference = ac.contract_ref
        WHERE ac.table_name = 'SECURITY'
          AND s.security_family = 'I'
        GROUP BY ac.table_name, ac.coa_account_name
        """
    )
    rows = cur.fetchall()
    print(rows if rows else "(none)")

cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92375])
# Search all account_contract_def for security family I or index
cur.execute(
    """
    SELECT coa_account_name, sql_expression
    FROM account_contract_def
    WHERE UPPER(sql_expression) LIKE '%SECURITY_FAMILY%'
       OR UPPER(sql_expression) LIKE '%''I''%'
    ORDER BY 1
    """
)
print("\n=== DEFS security_family ===")
for r in cur.fetchall():
    print(r)

# probe_future in other contexts
for ctx in [92375, 92382]:
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [ctx])
    cur.execute(
        """
        SELECT underlying_family, contract_type, COUNT(*)
        FROM future
        GROUP BY underlying_family, contract_type
        ORDER BY COUNT(*) DESC
        FETCH FIRST 10 ROWS ONLY
        """
    )
    print(f"\nFUTURE ctx {ctx}:", cur.fetchall())
    cur.execute(
        """
        SELECT underlying_family, contract_type, COUNT(*)
        FROM options
        GROUP BY underlying_family, contract_type
        ORDER BY COUNT(*) DESC
        FETCH FIRST 10 ROWS ONLY
        """
    )
    print(f"OPTIONS ctx {ctx}:", cur.fetchall())

conn.close()
