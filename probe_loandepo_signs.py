import json
from pathlib import Path
import oracledb

cfg = json.loads(Path(r"C:\Tools\rfo-mcp-0.6\config.json").read_text())
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute("SELECT COUNT(*), SUM(CASE WHEN contract_reference LIKE 'CDC_%' THEN 1 ELSE 0 END) FROM loandepo")
print("total, cdc:", cur.fetchone())
conn.close()
