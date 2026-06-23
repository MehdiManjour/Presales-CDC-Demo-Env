import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute("SELECT COUNT(*) FROM FUTURE")
print("total:", cur.fetchone()[0])

cur.execute("SELECT COUNT(*) FROM FUTURE WHERE CHECK_ERROR_NUMBER IS NOT NULL")
print("check errors:", cur.fetchone()[0])

cur.execute(
    """
    SELECT CHECK_ERROR_NUMBER, COUNT(*) FROM FUTURE
    WHERE CHECK_ERROR_NUMBER IS NOT NULL GROUP BY CHECK_ERROR_NUMBER
    """
)
print("error breakdown:", cur.fetchall())

cur.execute(
    """
    SELECT CONTRACT_TYPE, UNDERLYING_FAMILY, COUNT(*),
           SUM(CASE WHEN NOMINAL_POSITION IS NULL OR NOMINAL_POSITION=0 THEN 1 ELSE 0 END),
           SUM(CASE WHEN CONTRACT_MARKET_VALUE IS NULL THEN 1 ELSE 0 END),
           SUM(CASE WHEN TRADED_FUTURES_PRICE IS NULL THEN 1 ELSE 0 END)
    FROM FUTURE GROUP BY CONTRACT_TYPE, UNDERLYING_FAMILY
    """
)
print("by type/family:", cur.fetchall())

cur.execute("SELECT * FROM FUTURE WHERE ROWNUM=1")
cols = [d[0] for d in cur.description]
row = cur.fetchone()
print("\nNull cols sample:")
for c, v in zip(cols, row):
    if v is None:
        print(f"  {c}")

cur.execute(
    """
    SELECT CONTRACT_REFERENCE, NOMINAL_POSITION, CONTRACT_MARKET_VALUE, TRADED_FUTURES_PRICE,
           FUTURE_DELIVERY_DATE, TRADE_DATE, UNDERLYING_SECURITY, EXCHANGE_CODE,
           DISCOUNT_CURVE_NAME, LIQ_STLM, LONG_SHORT, CURRENCY_CODE
    FROM FUTURE WHERE ROWNUM=1
    """
)
print("\nkey sample:", cur.fetchone())

cur.execute("SELECT CT_CODE_USER FROM CONTRACT_TYPES WHERE CONTRACT_CATEGORY='FUTURE' FETCH FIRST 10 ROWS ONLY")
print("contract types:", cur.fetchall())

for col in ["CHECK_ERROR_STATUS","CHECK_ERROR_STATUS_A","CHECK_ERROR_STATUS_M","CHECK_ERROR_STATUS_V"]:
    cur.execute(f"SELECT COUNT(*) FROM FUTURE WHERE NVL({col},0)<>0")
    n = cur.fetchone()[0]
    if n:
        print(f"{col} non-zero:", n)

conn.close()
