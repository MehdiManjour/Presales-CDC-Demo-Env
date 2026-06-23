import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute(
    """
    SELECT
      SUM(CASE WHEN TOTAL IS NULL THEN 1 ELSE 0 END) AS NULL_TOTAL,
      SUM(CASE WHEN NAVPS IS NULL THEN 1 ELSE 0 END) AS NULL_NAVPS,
      SUM(CASE WHEN SHARES_OUTSTANDING IS NULL THEN 1 ELSE 0 END) AS NULL_SHARES,
      SUM(CASE WHEN NAV IS NULL THEN 1 ELSE 0 END) AS NULL_NAV,
      COUNT(*) AS TOTAL_CNT
    FROM SECURITY WHERE SECURITY_FAMILY = 'F'
    """
)
print("Null counts:", cur.fetchone())

cur.execute(
    """
    SELECT COUNT(*) FROM SECURITY
    WHERE SECURITY_FAMILY = 'F'
      AND (
        TOTAL IS NULL
        OR NAVPS IS NULL
        OR (SHARES_OUTSTANDING IS NOT NULL AND NAV IS NOT NULL)
        OR (SHARES_OUTSTANDING IS NULL AND NAV IS NULL)
      )
    """
)
print("CHK_064/165 violations:", cur.fetchone()[0])

conn.close()
