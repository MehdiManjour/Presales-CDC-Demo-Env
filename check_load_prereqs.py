import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(
    user=o["username"], password=o["password"],
    host=o["host"], port=o["port"], service_name=o["service_name"],
)
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute("SELECT COUNT(*) FROM LOANDEPO WHERE CONTRACT_REFERENCE LIKE 'CDC_%'")
print("existing CDC loandepo", cur.fetchone()[0])
cur.execute("SELECT COUNT(*) FROM ACCOUNT WHERE CONTRACT_REFERENCE LIKE 'CDC_%'")
print("existing CDC account", cur.fetchone()[0])
cur.execute("SELECT COUNT(*) FROM DEAL_BOOK WHERE BOOK_CODE = 'MM_DB1'")
print("book MM_DB1", cur.fetchone()[0])
cur.execute("SELECT DATA_USED FROM IMPORT_SOURCE WHERE DATA_USED = 'DB_IMPORT'")
print("import source DB_IMPORT", cur.fetchone())
conn.close()
