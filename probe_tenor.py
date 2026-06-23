import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute(
    "SELECT NAME, DESCRIPTION FROM TENOR WHERE UPPER(NAME) LIKE '%M%' FETCH FIRST 20 ROWS ONLY"
)
print(cur.fetchall())
cur.execute("SELECT DISTINCT TENOR FROM LOANDEPO WHERE TENOR IS NOT NULL FETCH FIRST 15 ROWS ONLY")
print("ld", cur.fetchall())
conn.close()
