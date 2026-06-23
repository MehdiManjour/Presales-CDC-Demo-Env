import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()

cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92367])
cur.execute(
    """
    SELECT CONTRACT_TYPE, UNDERLYING_FAMILY, CURRENCY_CODE, LONG_SHORT,
           NOMINAL_POSITION, CONTRACT_MARKET_VALUE, TRADED_FUTURES_PRICE,
           QUOTED_FUTURES_PRICE, FUTURE_DELIVERY_DATE, TRADE_DATE,
           EXCHANGE_CODE, DISCOUNT_CURVE_NAME, LIQ_STLM, DELIVERY_TYPE,
           AGREED_SETTLEMENT_VALUE, UNSETTLED, EXCLUDE_FROM_NETTING,
           FOR_THIRD_PARTY, CROSS_BORDER, SETTLEMENT_SYS_FAILURE, STATUS4EYES,
           UNDERLYING_SECURITY, IMPORT_SOURCE, DAILY_DELIVERY, STOCK_FINANCING
    FROM FUTURE WHERE ROWNUM <= 2
    """
)
for r in cur.fetchall():
    print(r)

conn.close()
