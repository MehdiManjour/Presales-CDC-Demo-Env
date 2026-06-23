import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

status_cols = [
    r[0] for r in cur.execute(
        """
        SELECT column_name FROM user_tab_columns
        WHERE table_name='OPTIONS' AND column_name LIKE 'CHECK_ERROR_STATUS%'
        ORDER BY column_name
        """
    )
]
print("status cols:", len(status_cols))

bad = 0
for col in status_cols:
    cur.execute(
        f"SELECT COUNT(*) FROM OPTIONS WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND NVL({col},0) <> 0"
    )
    n = cur.fetchone()[0]
    if n:
        print(f"  {col}: {n}")
        bad += n

print("total non-zero status flags:", bad)
cur.execute("SELECT COUNT(*) FROM OPTIONS WHERE CHECK_ERROR_NUMBER IS NOT NULL")
print("CHECK_ERROR_NUMBER:", cur.fetchone()[0])

conn.close()
