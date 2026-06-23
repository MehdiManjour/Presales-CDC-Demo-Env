import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(
    user=o["username"],
    password=o["password"],
    host=o["host"],
    port=o["port"],
    service_name=o["service_name"],
)
cur = conn.cursor()

queries = [
    ("parameters app", "SELECT PARAMETER_NAME, PARAMETER_VALUE FROM PARAMETERS WHERE UPPER(PARAMETER_NAME) LIKE '%APP%' OR UPPER(PARAMETER_VALUE) LIKE '%APP_DIR%' FETCH FIRST 20 ROWS ONLY"),
    ("parameters dir", "SELECT PARAMETER_NAME, PARAMETER_VALUE FROM PARAMETERS WHERE UPPER(PARAMETER_NAME) LIKE '%DIR%' FETCH FIRST 20 ROWS ONLY"),
    ("cd_fdw", "SELECT TABLE_NAME, COLUMN_NAME FROM TABLE_COLUMNS WHERE TABLE_NAME = 'PARAMETERS' ORDER BY COLUMN_ID"),
]

for label, q in queries:
    try:
        cur.execute(q)
        rows = cur.fetchall()
        print(f"\n=== {label} ({len(rows)}) ===")
        for r in rows[:15]:
            print(r)
    except Exception as e:
        print(f"\n=== {label} ERROR: {e} ===")

conn.close()
