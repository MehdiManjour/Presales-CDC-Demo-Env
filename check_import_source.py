import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.execute("SELECT COLUMN_NAME FROM TABLE_COLUMNS WHERE TABLE_NAME='IMPORT_SOURCE' ORDER BY COLUMN_ID")
cols = [r[0] for r in cur.fetchall()]
print("cols", cols)
cur.execute("SELECT * FROM IMPORT_SOURCE WHERE ROWNUM <= 10")
rows = cur.fetchall()
for r in rows:
    print(dict(zip(cols, r)))
cur.execute("SELECT COUNT(*) FROM IMPORT_SOURCE WHERE CODE = 'DB_IMPORT'")
print("db_import count", cur.fetchone()[0])
conn.close()
