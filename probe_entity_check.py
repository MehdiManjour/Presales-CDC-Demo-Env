import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute(
    """
    SELECT ENTITY_CODE, CHECK_ERROR_STATUS_V
    FROM ENTITY WHERE ENTITY_CODE IN ('1000000','810978')
    """
)
print(cur.fetchall())

cur.execute("SELECT pack_parameters.get_administration_parameters('RECHECK','RCO_FK_PARENT_VALID') FROM dual")
print("RCO_FK_PARENT_VALID:", cur.fetchone()[0])

conn.close()
