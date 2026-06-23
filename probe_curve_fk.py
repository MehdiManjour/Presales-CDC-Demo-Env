import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute(
    "SELECT CURVE_NAME, CCY_CODE FROM MKT_IR_CURVE WHERE CURVE_NAME LIKE 'Courbe_EUR%' FETCH FIRST 5 ROWS ONLY"
)
print("MKT_IR_CURVE:", cur.fetchall())
cur.execute(
    "SELECT CURVE_NAME FROM MKT_REFERENCE_CURVE WHERE CURVE_NAME = 'Courbe_EUR' FETCH FIRST 3 ROWS ONLY"
)
print("MKT_REFERENCE_CURVE:", cur.fetchall())
conn.close()
