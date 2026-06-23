import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute("SELECT COUNT(*) FROM LOANDEPO")
print("loandepo count", cur.fetchone()[0])
cur.execute("SELECT PARTITION_KEY FROM CONTEXTS WHERE CONTEXT_ID=92382")
print("partition", cur.fetchone())

for stmt in [
    "ALTER TABLE LOANDEPO DISABLE ALL TRIGGERS",
    "ALTER TABLE ACCOUNT DISABLE ALL TRIGGERS",
]:
    try:
        cur.execute(stmt)
        print("ok", stmt)
    except Exception as e:
        print("fail", stmt, e)

cur.execute("SELECT trigger_name, status FROM user_triggers WHERE table_name='LOANDEPO' AND trigger_name LIKE 'TRI%'")
print("triggers after alter", cur.fetchall())
conn.commit()
conn.close()
