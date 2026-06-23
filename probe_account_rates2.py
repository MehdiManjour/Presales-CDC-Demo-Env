import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute(
    """
    SELECT RATE_TYPE, INTEREST_RATE, CURVE_NAME, TENOR, FIXING_RULE,
           VALUE_DATE, FIRST_FIXING_DATE, ACCOUNT_TYPE, BALANCE
    FROM ACCOUNT
    WHERE RATE_TYPE = 'FLOATING' AND CURVE_NAME IS NOT NULL
    FETCH FIRST 5 ROWS ONLY
    """
)
print("FLOATING samples:")
for r in cur.fetchall():
    print(r)

cur.execute(
    """
    SELECT RATE_TYPE, INTEREST_RATE, CURVE_NAME, TENOR, FIXING_RULE,
           MKT_SPREAD, RESET_FREQUENCY, FIRST_FIXING_DATE
    FROM ACCOUNT
    WHERE RATE_TYPE = 'FIXED' AND INTEREST_RATE IS NOT NULL AND INTEREST_RATE > 0
    FETCH FIRST 5 ROWS ONLY
    """
)
print("\nFIXED samples:")
for r in cur.fetchall():
    print(r)

cur.execute(
    """
    SELECT CURVE_NAME, COUNT(*) FROM ACCOUNT
    WHERE RATE_TYPE='FLOATING' AND CURVE_NAME IS NOT NULL
    GROUP BY CURVE_NAME ORDER BY COUNT(*) DESC FETCH FIRST 10 ROWS ONLY
    """
)
print("\nTop curves:", cur.fetchall())

cur.execute(
    """
    SELECT TENOR, COUNT(*) FROM ACCOUNT
    WHERE RATE_TYPE='FLOATING' AND TENOR IS NOT NULL
    GROUP BY TENOR ORDER BY COUNT(*) DESC FETCH FIRST 10 ROWS ONLY
    """
)
print("Top tenors:", cur.fetchall())

# CDC sample fields
cur.execute(
    """
    SELECT ACCOUNT_TYPE, VALUE_DATE, CURVE_NAME, TENOR, FIXING_RULE,
           RESET_FREQUENCY, FIRST_FIXING_DATE, MKT_SPREAD, INTEREST_RATE
    FROM ACCOUNT WHERE ACCOUNT_REFERENCE LIKE 'CDC_%' AND ROWNUM <= 2
    """
)
print("\nCDC sample:", cur.fetchall())

conn.close()
