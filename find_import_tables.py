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
cur.execute(
    "SELECT TABLE_NAME FROM USER_TABLES WHERE TABLE_NAME LIKE '%IMPORT%' ORDER BY 1"
)
print("import tables:", [r[0] for r in cur.fetchall()])
conn.close()
