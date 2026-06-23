import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute("UPDATE OPTIONS SET VOLATILITY = VOLATILITY WHERE CONTRACT_REFERENCE = 'CDC_OPT_00139202'")
conn.commit()
cur.execute(
    "SELECT CHECK_ERROR_STATUS, CHECK_ERROR_STATUS_V FROM OPTIONS WHERE CONTRACT_REFERENCE='CDC_OPT_00139202'"
)
print("after touch update:", cur.fetchone())

conn.close()
