import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute(
    """
    SELECT CONTRACT_REFERENCE, CHECK_ERROR_STATUS, CHECK_ERROR_STATUS_V,
           CHECK_ERROR_NUMBER, VOLATILITY, CALL_PUT
    FROM OPTIONS
    WHERE CONTRACT_REFERENCE IN ('CDC_OPT_00139201','CDC_OPT_00139202')
  """
)
for r in cur.fetchall():
    print(r)

conn.close()
