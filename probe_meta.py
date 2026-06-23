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
for t in ["TABLE_COLUMNS", "TABLE_CONSTRAINTS"]:
    cur.execute(
        "SELECT COLUMN_NAME FROM TABLE_COLUMNS WHERE TABLE_NAME = :t ORDER BY COLUMN_ID",
        {"t": t},
    )
    print(t, [r[0] for r in cur.fetchall()])
conn.close()
