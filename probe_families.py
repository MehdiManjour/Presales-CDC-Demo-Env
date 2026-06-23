import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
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
    "SELECT SECURITY_FAMILY, COUNT(*) FROM SECURITY GROUP BY SECURITY_FAMILY ORDER BY 1"
)
print(cur.fetchall())
conn.close()
