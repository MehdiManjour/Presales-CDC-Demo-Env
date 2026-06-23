import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute("UPDATE OPTIONS SET VOLATILITY = VOLATILITY WHERE CONTRACT_REFERENCE LIKE 'CDC_%'")
conn.commit()
print("touched", cur.rowcount)
for col in [
    "CHECK_ERROR_STATUS",
    "CHECK_ERROR_STATUS_A",
    "CHECK_ERROR_STATUS_B",
    "CHECK_ERROR_STATUS_L",
    "CHECK_ERROR_STATUS_S",
    "CHECK_ERROR_STATUS_V",
]:
    cur.execute(f"SELECT COUNT(*) FROM OPTIONS WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND NVL({col},0)<>0")
    n = cur.fetchone()[0]
    if n:
        print(col, n)
print("done")
conn.close()
