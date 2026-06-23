import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute(
    """
    SELECT SECURITY_REFERENCE, TOTAL, NAV, NAVPS, SHARES_OUTSTANDING,
           BID_PRICE, OFFER_PRICE, UNITY_NOMINAL, CURRENCY_CODE, IS_FUND
    FROM SECURITY WHERE SECURITY_FAMILY = 'F' AND ROWNUM <= 5
    """
)
print("Sample funds:")
for r in cur.fetchall():
    print(r)

cur.execute(
    """
    SELECT TOTAL, COUNT(*) FROM SECURITY WHERE SECURITY_FAMILY = 'F'
    GROUP BY TOTAL ORDER BY COUNT(*) DESC FETCH FIRST 10 ROWS ONLY
    """
)
print("\nTOTAL distribution:", cur.fetchall())

cur.execute(
    """
    SELECT SUM(NOMINAL) AS POS_NOMINAL, COUNT(*) AS POS_CNT
    FROM SECURITY_POSITIONS sp
    WHERE EXISTS (
        SELECT 1 FROM SECURITY s
        WHERE s.SECURITY_REFERENCE = sp.SECURITY_REFERENCE
          AND s.SECURITY_FAMILY = 'F'
    )
    """
)
print("\nFund positions aggregate:", cur.fetchone())

cur.execute(
    """
    SELECT sp.SECURITY_REFERENCE, sp.NOMINAL, s.TOTAL, s.NAVPS, s.BID_PRICE
    FROM SECURITY_POSITIONS sp
    JOIN SECURITY s ON s.SECURITY_REFERENCE = sp.SECURITY_REFERENCE
    WHERE s.SECURITY_FAMILY = 'F' AND ROWNUM <= 5
    """
)
print("\nFund position samples:")
for r in cur.fetchall():
    print(r)

for ctx in [92375, 92367, 91520]:
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [ctx])
    cur.execute(
        """
        SELECT COUNT(*) FROM SECURITY
        WHERE SECURITY_FAMILY = 'F' AND TOTAL IS NOT NULL AND TOTAL > 0
        """
    )
    n = cur.fetchone()[0]
    if n:
        cur.execute(
            """
            SELECT MIN(TOTAL), MAX(TOTAL), ROUND(AVG(TOTAL), 2), COUNT(*)
            FROM SECURITY WHERE SECURITY_FAMILY = 'F' AND TOTAL > 0
            """
        )
        print(f"\nctx {ctx} TOTAL stats:", cur.fetchone())
        cur.execute(
            """
            SELECT TOTAL, NAV, NAVPS, SHARES_OUTSTANDING, BID_PRICE
            FROM SECURITY WHERE SECURITY_FAMILY = 'F' AND TOTAL > 0
            FETCH FIRST 3 ROWS ONLY
            """
        )
        for r in cur.fetchall():
            print(" ", r)

conn.close()
