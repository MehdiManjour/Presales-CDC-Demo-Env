import json
from pathlib import Path
import oracledb

cfg = json.loads(Path(r"C:\Tools\rfo-mcp-0.6\config.json").read_text())
o = cfg["oracle"]
conn = oracledb.connect(
    user=o["username"],
    password=o["password"],
    host=o["host"],
    port=o["port"],
    service_name=o["service_name"],
)
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute(
    "SELECT coa_node_name FROM account_set_item WHERE account_set_id = 8657457196564302 ORDER BY 1"
)
print("Existing items:", [r[0] for r in cur.fetchall()])
conn.close()
