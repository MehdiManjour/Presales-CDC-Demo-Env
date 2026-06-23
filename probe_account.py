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
for col in ["MATURITY_EFF", "START_DATE", "END_DATE", "VALUE_DATE", "DEAL_DATE"]:
    cur.execute(
        "SELECT DATA_TYPE FROM TABLE_COLUMNS WHERE TABLE_NAME='ACCOUNT' AND COLUMN_NAME=:c",
        {"c": col},
    )
    row = cur.fetchone()
    print(col, row[0] if row else None)
conn.close()
