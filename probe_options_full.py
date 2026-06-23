import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute("SELECT COUNT(*) FROM OPTIONS")
print("total:", cur.fetchone()[0])

cur.execute("SELECT COUNT(*) FROM OPTIONS WHERE CHECK_ERROR_NUMBER IS NOT NULL")
print("check errors:", cur.fetchone()[0])

cur.execute(
    """
    SELECT CHECK_ERROR_NUMBER, COUNT(*) FROM OPTIONS
    WHERE CHECK_ERROR_NUMBER IS NOT NULL
    GROUP BY CHECK_ERROR_NUMBER ORDER BY COUNT(*) DESC
    """
)
print("error breakdown:", cur.fetchall())

# Sample one row - all columns that are null
cur.execute("SELECT * FROM OPTIONS WHERE ROWNUM = 1")
cols = [d[0] for d in cur.description]
row = cur.fetchone()
print("\nNull columns on sample:")
for c, v in zip(cols, row):
    if v is None:
        print(f"  {c}")

cur.execute(
    """
    SELECT CONTRACT_REFERENCE, BOOK_CODE, CONTRACT_TYPE, CURRENCY_CODE, LONG_SHORT,
           NOMINAL_POSITION, CALL_PUT, STRIKE, EXPIRY_DATE, PREMIUM, VOLATILITY,
           EXCHANGE_CODE, UNDERLYING_FAMILY, UNDERLYING_SECURITY, TRADE_DATE,
           DISCOUNT_CURVE_NAME, LIQ_STLM, IMPORT_SOURCE, DEAL_STATUS
    FROM OPTIONS WHERE ROWNUM = 1
    """
)
print("\nKey fields sample:", cur.fetchone())

# Valid contract types for OPTIONS
cur.execute(
    """
    SELECT CT_CODE_USER, CONTRACT_CATEGORY FROM CONTRACT_TYPES
    WHERE CONTRACT_CATEGORY = 'OPTIONS' FETCH FIRST 15 ROWS ONLY
    """
)
print("\nOPTIONS contract types:", cur.fetchall())

# Valid exchange codes (entities)
cur.execute(
    """
    SELECT ENTITY_CODE FROM ENTITY WHERE ROWNUM <= 10
    """
)
print("entities sample:", [r[0] for r in cur.fetchall()])

# Reference options from another context
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92367])
cur.execute(
    """
    SELECT CONTRACT_TYPE, UNDERLYING_FAMILY, CURRENCY_CODE, LONG_SHORT, CALL_PUT,
           ROUND(NOMINAL_POSITION,2), STRIKE, EXPIRY_DATE, PREMIUM, VOLATILITY,
           EXCHANGE_CODE, DISCOUNT_CURVE_NAME, LIQ_STLM, DELIVERY_TYPE, UNSETTLED,
           EXCLUDE_FROM_NETTING, FOR_THIRD_PARTY, CROSS_BORDER, SETTLEMENT_SYS_FAILURE,
           STATUS4EYES, PREMIUM_CURRENCY, CONTRACT_MARKET_VALUE, DISCOUNT_FACTOR
    FROM OPTIONS WHERE ROWNUM <= 2
    """
)
print("\n92367 reference:")
for r in cur.fetchall():
    print(r)

conn.close()
