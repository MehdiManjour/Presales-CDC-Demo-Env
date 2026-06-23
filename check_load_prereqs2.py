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

for t in ["ACCOUNT", "LOANDEPO"]:
    cur.execute(
        """
        SELECT COLUMN_NAME FROM TABLE_COLUMNS
        WHERE TABLE_NAME = :t
          AND (COLUMN_NAME LIKE '%REFERENCE%' OR COLUMN_NAME LIKE '%CONTRACT%'
               OR COLUMN_NAME LIKE '%ACCOUNT%')
        ORDER BY COLUMN_ID
        """,
        {"t": t},
    )
    print(t, [r[0] for r in cur.fetchall()])

cur.execute("SELECT * FROM ACCOUNT WHERE ROWNUM = 1")
cols = [d[0] for d in cur.description]
print("account cols sample", cols[:20])
row = cur.fetchone()
if row:
    d = dict(zip(cols, row))
    for k in cols:
        if d.get(k) and str(d[k]).startswith("CDC"):
            print("found", k, d[k])

cur.execute("SELECT COUNT(*) FROM DEAL_BOOK WHERE BOOK_CODE = 'MM_DB1'")
print("MM_DB1 count", cur.fetchone()[0])
cur.execute("SELECT DATA_USED FROM IMPORT_SOURCE WHERE DATA_USED = 'DB_IMPORT'")
print("DB_IMPORT", cur.fetchone())
conn.close()
