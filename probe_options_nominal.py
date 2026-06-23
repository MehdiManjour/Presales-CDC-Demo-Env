import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute("SELECT COUNT(*) FROM OPTIONS")
print("Total OPTIONS:", cur.fetchone()[0])

cur.execute(
    """
    SELECT COUNT(*) FROM OPTIONS
    WHERE NOMINAL_POSITION IS NULL OR NOMINAL_POSITION = 0
    """
)
print("Bad NOMINAL_POSITION:", cur.fetchone()[0])

cur.execute(
    """
    SELECT CONTRACT_TYPE, UNDERLYING_FAMILY, COUNT(*),
           SUM(CASE WHEN NOMINAL_POSITION IS NULL OR NOMINAL_POSITION = 0 THEN 1 ELSE 0 END) AS BAD
    FROM OPTIONS
    GROUP BY CONTRACT_TYPE, UNDERLYING_FAMILY
    ORDER BY COUNT(*) DESC
    """
)
print("\nBy type/family:")
for r in cur.fetchall():
    print(r)

cur.execute(
    """
    SELECT CONTRACT_REFERENCE, CONTRACT_TYPE, UNDERLYING_FAMILY, NOMINAL_POSITION,
           CONTRACT_MARKET_VALUE, UNDERLYING_SECURITY, STRIKE, PREMIUM
    FROM OPTIONS WHERE NOMINAL_POSITION IS NULL OR NOMINAL_POSITION = 0
    FETCH FIRST 8 ROWS ONLY
    """
)
print("\nSamples bad:")
for r in cur.fetchall():
    print(r)

cur.execute(
    """
    SELECT CONTRACT_REFERENCE, CONTRACT_TYPE, UNDERLYING_FAMILY, NOMINAL_POSITION
    FROM OPTIONS WHERE NOMINAL_POSITION IS NOT NULL AND NOMINAL_POSITION <> 0
    FETCH FIRST 5 ROWS ONLY
    """
)
print("\nSamples good:")
for r in cur.fetchall():
    print(r)

cur.execute("SELECT COUNT(*) FROM OPTIONS WHERE CONTRACT_REFERENCE LIKE 'CDC_%'")
print("\nCDC options:", cur.fetchone()[0])

cur.execute("SELECT COUNT(*) FROM OPTIONS WHERE CHECK_ERROR_NUMBER IS NOT NULL")
print("With check errors:", cur.fetchone()[0])

conn.close()
