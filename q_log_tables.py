import json, oracledb
cfg=json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o=cfg["oracle"]
conn=oracledb.connect(user=o["username"],password=o["password"],host=o["host"],port=o["port"],service_name=o["service_name"])
cur=conn.cursor()
cur.callproc('PACK_CONTEXT.CONTEXTID_OPEN', [92382])
cur.execute("""
SELECT table_name FROM user_tables
WHERE table_name LIKE '%LOG%'
  AND (table_name LIKE '%IMPORT%' OR table_name LIKE '%LOAD%' OR table_name LIKE '%STAGING%')
ORDER BY table_name
""")
for t in [r[0] for r in cur.fetchall()][:30]:
    print(t)
conn.close()
