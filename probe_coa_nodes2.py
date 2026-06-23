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

for pat in ["%LORI%", "%OPTION%", "%FUTURE%", "%DERIV%", "%FX%", "%SWAP%"]:
    cur.execute(
        """
        SELECT coa_node_name, coa_parent_node_name, coa_node_desc
        FROM coa_node
        WHERE UPPER(coa_node_name) LIKE :p
        ORDER BY coa_node_name
        """,
        {"p": pat.upper()},
    )
    rows = cur.fetchall()
    if rows:
        print(f"\n=== COA_NODE {pat} ===")
        for r in rows:
            print(r)

print("\n=== CDC options/future contract types ===")
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute(
    "SELECT contract_type, COUNT(*) FROM options WHERE contract_reference LIKE 'CDC_%' GROUP BY contract_type"
)
print("OPTIONS", cur.fetchall())
cur.execute(
    "SELECT contract_type, COUNT(*) FROM future WHERE contract_reference LIKE 'CDC_%' GROUP BY contract_type"
)
print("FUTURE", cur.fetchall())

conn.close()
