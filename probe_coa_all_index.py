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
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92375])

cur.execute("SELECT coa_node_name, coa_parent_node_name FROM coa_node ORDER BY coa_node_name")
all_nodes = cur.fetchall()
print(f"Total COA nodes: {len(all_nodes)}")
for n in all_nodes:
    name = n[0] or ""
    if "IND" in name.upper() or "FUTUR" in name.upper() or "OPT" in name.upper():
        print(n)

# Check EXCHANGE_OPTION mapping - might be index-related
cur.execute(
    """
    SELECT coa_account_name, COUNT(*) FROM account_contract
    WHERE table_name = 'EXCHANGE_OPTION'
    GROUP BY coa_account_name
    """
)
print("\nEXCHANGE_OPTION COA:", cur.fetchall())

cur.execute(
    """
    SELECT coa_account_name, sql_expression FROM account_contract_def
    WHERE coa_account_name LIKE '%ExOpt%' OR sql_expression LIKE '%EXCHANGE%'
    """
)
print("EXCHANGE defs:", cur.fetchall())

conn.close()
