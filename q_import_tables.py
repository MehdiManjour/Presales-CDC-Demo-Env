import json, oracledb
cfg=json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o=cfg["oracle"]
conn=oracledb.connect(user=o["username"],password=o["password"],host=o["host"],port=o["port"],service_name=o["service_name"])
cur=conn.cursor()
cur.execute("""
SELECT table_name FROM user_tables
WHERE UPPER(table_name) LIKE '%IMPORT%'
   OR UPPER(table_name) LIKE '%STAGING%'
   OR UPPER(table_name) LIKE '%LOAD%'
ORDER BY table_name
""")
tables=[r[0] for r in cur.fetchall()]
print('tables', len(tables))
for t in tables[:40]:
    print(t)
conn.close()
