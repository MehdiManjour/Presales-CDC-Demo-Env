import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute("SELECT * FROM CONTEXTS WHERE CONTEXT_ID = 92382")
cols = [d[0] for d in cur.description]
print(dict(zip(cols, cur.fetchone())))
cur.execute("SELECT DISTINCT PARTITION_KEY FROM DEAL_BOOK WHERE BOOK_CODE='MM_DB1'")
print("MM_DB1 partition", cur.fetchall())
conn.close()
