import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()

# Search any context for funds with TOTAL
cur.execute(
    """
    SELECT /*+ PARALLEL(8) */ COUNT(*)
    FROM SECURITY
    WHERE SECURITY_FAMILY = 'F' AND TOTAL IS NOT NULL AND TOTAL > 0
    """
)
print("All contexts funds with TOTAL>0:", cur.fetchone()[0])

cur.execute(
    """
    SELECT TOTAL, NAV, NAVPS, SHARES_OUTSTANDING, BID_PRICE, SECURITY_REFERENCE
    FROM SECURITY
    WHERE SECURITY_FAMILY = 'F' AND TOTAL > 0 AND ROWNUM <= 10
    """
)
rows = cur.fetchall()
print("Samples:", rows)

if rows:
    cur.execute(
        """
        SELECT MIN(TOTAL), MAX(TOTAL), ROUND(AVG(TOTAL), 2)
        FROM SECURITY WHERE SECURITY_FAMILY = 'F' AND TOTAL > 0
        """
    )
    print("Stats:", cur.fetchone())

# Ratio TOTAL vs position nominal in 92382
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute(
    """
    SELECT ROUND(AVG(sp.NOMINAL), 2), ROUND(MIN(sp.NOMINAL), 2), ROUND(MAX(sp.NOMINAL), 2)
    FROM SECURITY_POSITIONS sp
    JOIN SECURITY s ON s.SECURITY_REFERENCE = sp.SECURITY_REFERENCE
    WHERE s.SECURITY_FAMILY = 'F'
    """
)
print("\nPosition nominal stats:", cur.fetchone())

conn.close()
