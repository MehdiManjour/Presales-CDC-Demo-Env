import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute("SELECT COUNT(*) FROM LOANDEPO WHERE CONTRACT_REFERENCE LIKE 'CDC_%'")
print("CDC total:", cur.fetchone()[0])

cur.execute(
    """
    SELECT COUNT(*) FROM LOANDEPO
    WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
      AND MATURITY_DATE <= VALUE_DATE
    """
)
print("maturity <= value_date:", cur.fetchone()[0])

cur.execute(
    """
    SELECT MIN(MATURITY_DATE), MAX(MATURITY_DATE), AVG(MATURITY_DATE - VALUE_DATE)
    FROM LOANDEPO WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
    """
)
print("min/max maturity, avg days to maturity:", cur.fetchone())

cur.execute(
    """
    SELECT
      ROUND(AVG(MATURITY_DATE - VALUE_DATE)) AS AVG_DAYS,
      MIN(MATURITY_DATE - VALUE_DATE) AS MIN_DAYS,
      MAX(MATURITY_DATE - VALUE_DATE) AS MAX_DAYS
    FROM LOANDEPO
    WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
      AND MATURITY_DATE > VALUE_DATE
    """
)
print("stats where maturity > value:", cur.fetchone())

cur.execute(
    """
    SELECT CONTRACT_TYPE,
           SUM(CASE WHEN MATURITY_DATE <= VALUE_DATE THEN 1 ELSE 0 END) AS BAD,
           COUNT(*) AS TOTAL
    FROM LOANDEPO WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
    GROUP BY CONTRACT_TYPE
    """
)
print("\nBy contract type (bad/total):")
for r in cur.fetchall():
    print(r)

cur.execute(
    """
    SELECT CONTRACT_REFERENCE, VALUE_DATE, MATURITY_DATE, CONTRACT_TYPE
    FROM LOANDEPO
    WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND MATURITY_DATE <= VALUE_DATE
    FETCH FIRST 5 ROWS ONLY
    """
)
print("\nSamples bad:")
for r in cur.fetchall():
    print(r)

conn.close()
