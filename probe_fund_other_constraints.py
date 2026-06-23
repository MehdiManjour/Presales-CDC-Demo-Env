import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

# After setting accrual_basis null, check other fund constraints
checks = [
    ("CHK_064 total not null", "TOTAL IS NULL"),
    ("CHK_165 navps", "NAVPS IS NULL OR (SHARES_OUTSTANDING IS NOT NULL AND NAV IS NOT NULL) OR (SHARES_OUTSTANDING IS NULL AND NAV IS NULL)"),
    ("CHK_014 accrual in list when set", "ACCRUAL_BASIS IS NOT NULL AND ACCRUAL_BASIS NOT IN ('1','2','3','4','5','B')"),
]

for name, cond in checks:
    cur.execute(f"SELECT COUNT(*) FROM SECURITY WHERE SECURITY_FAMILY='F' AND ({cond})")
    print(f"{name}: {cur.fetchone()[0]}")

conn.close()
