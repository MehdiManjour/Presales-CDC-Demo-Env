import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute("SELECT COUNT(*) FROM OPTIONS WHERE CHECK_ERROR_NUMBER IS NOT NULL")
print("check errors:", cur.fetchone()[0])

cur.execute("SELECT CHECK_ERROR_NUMBER, COUNT(*) FROM OPTIONS GROUP BY CHECK_ERROR_NUMBER")
print("all:", cur.fetchall())

# After nominal fix only - what constraints would still fail
checks = [
    ("CHK_003 nominal", "nominal_position IS NULL OR nominal_position = 0"),
    ("CHK_011 call_put", "call_put IS NULL"),
    ("CHK_013 strike", "strike IS NULL"),
]
for name, cond in checks:
    cur.execute(f"SELECT COUNT(*) FROM OPTIONS WHERE {cond}")
    print(f"{name}: {cur.fetchone()[0]}")

conn.close()
