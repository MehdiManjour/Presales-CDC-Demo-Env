import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

for code in ['FR0000130809', 'SG_FEB', '1000000', '810978']:
    cur.execute("SELECT COUNT(*) FROM ENTITY WHERE ENTITY_CODE = :c", {"c": code})
    print(code, cur.fetchone()[0])

cur.execute(
    """
    SELECT ENTITY_CODE FROM ENTITY
    WHERE ENTITY_CODE LIKE 'FR%' FETCH FIRST 5 ROWS ONLY
    """
)
print("FR entities:", cur.fetchall())

cur.execute("SELECT COUNT(*) FROM MKT_REFERENCE_CURVE WHERE CURVE_NAME='Courbe_EUR' AND CURVE_TYPE='R'")
print("Courbe_EUR ref curve:", cur.fetchone()[0])

cur.execute("SELECT COUNT(*) FROM IMPORT_SOURCE WHERE CODE='DB_IMPORT'")
print("DB_IMPORT:", cur.fetchone()[0])

conn.close()
