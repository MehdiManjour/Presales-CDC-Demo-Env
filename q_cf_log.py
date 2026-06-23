import json, oracledb
cfg=json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o=cfg["oracle"]
conn=oracledb.connect(user=o["username"],password=o["password"],host=o["host"],port=o["port"],service_name=o["service_name"])
cur=conn.cursor()
cur.execute("SELECT column_name FROM user_tab_columns WHERE table_name='CF_IMPORT_LOG' ORDER BY column_id")
cols=[r[0] for r in cur.fetchall()]
print('cols', cols)
cur.execute("SELECT * FROM CF_IMPORT_LOG WHERE ROWNUM <= 5 ORDER BY 1 DESC")
# try recent
try:
    cur.execute("SELECT * FROM (SELECT * FROM CF_IMPORT_LOG ORDER BY ROWID DESC) WHERE ROWNUM <= 10")
    rows=cur.fetchall()
    for r in rows:
        d=dict(zip(cols,r))
        print({k:d[k] for k in cols[:12]})
except Exception as e:
    print('err', e)
# search hash
for sql in [
    "SELECT * FROM CF_IMPORT_LOG WHERE UPPER(TO_CHAR(IMPORT_FILE)) LIKE '%5448B8A2%' AND ROWNUM <= 5",
    "SELECT * FROM CF_IMPORT_LOG WHERE UPPER(TO_CHAR(FILE_NAME)) LIKE '%5448B8A2%' AND ROWNUM <= 5",
]:
    try:
        cur.execute(sql)
        print('found', sql, cur.fetchall())
    except Exception as e:
        print('skip', str(e)[:80])
conn.close()
