import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

CONSTRAINT = """
(security_family <> 'F') OR (
  navps IS NOT NULL
  AND NOT (shares_outstanding IS NOT NULL AND nav IS NOT NULL)
  AND NOT (shares_outstanding IS NULL AND nav IS NULL)
)
"""

cur.execute(f"SELECT COUNT(*) FROM SECURITY WHERE SECURITY_FAMILY='F' AND NOT ({CONSTRAINT})")
print("Violations:", cur.fetchone()[0])

cur.execute(
    """
    SELECT NAVPS, SHARES_OUTSTANDING, NAV, COUNT(*)
    FROM SECURITY WHERE SECURITY_FAMILY='F'
    GROUP BY NAVPS, SHARES_OUTSTANDING, NAV
    """
)
print("Distribution:", cur.fetchall())

cur.execute(
    """
    SELECT SECURITY_REFERENCE, TOTAL, NAVPS, SHARES_OUTSTANDING, NAV, BID_PRICE
    FROM SECURITY WHERE SECURITY_FAMILY='F' AND ROWNUM <= 5
    """
)
print("Samples:")
for r in cur.fetchall():
    print(r)

conn.close()
