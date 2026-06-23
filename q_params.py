import json, oracledb
cfg=json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o=cfg["oracle"]
conn=oracledb.connect(user=o["username"],password=o["password"],host=o["host"],port=o["port"],service_name=o["service_name"])
cur=conn.cursor()
cur.execute("SELECT column_name FROM user_tab_columns WHERE table_name='PARAMETERS' ORDER BY column_id")
print('cols', [r[0] for r in cur.fetchall()])
for sql in [
    "SELECT TYPE_PARAMETER, DATA_USED FROM PARAMETERS WHERE TYPE_PARAMETER LIKE '%APP%' FETCH FIRST 30 ROWS ONLY",
    "SELECT TYPE_PARAMETER, DATA_USED FROM PARAMETERS WHERE DATA_USED LIKE '%APP%' FETCH FIRST 30 ROWS ONLY",
]:
    try:
        cur.execute(sql)
        rows=cur.fetchall()
        print(sql, 'count', len(rows))
        for r in rows[:10]: print(r)
    except Exception as e:
        print('err', e)
conn.close()
