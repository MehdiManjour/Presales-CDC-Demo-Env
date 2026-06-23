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
cur.execute("SELECT coa_node_name FROM coa_node ORDER BY 1")
nodes = [r[0] for r in cur.fetchall()]
for n in nodes:
    print(n)
conn.close()
