"""Test single FUTURE row update."""
import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute("SELECT SECURITY_REFERENCE FROM SECURITY WHERE SECURITY_FAMILY='I' AND ROWNUM=1")
idx = cur.fetchone()[0]

sql = """
UPDATE FUTURE SET
    CONTRACT_TYPE = 'FUTURE',
    UNDERLYING_FAMILY = 'J',
    UNDERLYING_SECURITY = :idx,
    CURRENCY_CODE = 'EUR',
    LONG_SHORT = 'L',
    NOMINAL_POSITION = 3333333.33,
    TRADED_FUTURES_PRICE = 4850,
    QUOTED_FUTURES_PRICE = 4852,
    CONTRACT_MARKET_VALUE = 3266666.66,
    FUTURE_DELIVERY_DATE = TO_DATE('20250630','YYYYMMDD'),
    EXCHANGE_CODE = '1000000',
    DISCOUNT_CURVE_NAME = 'Courbe_EUR',
    LIQ_STLM = 'K',
    DELIVERY_TYPE = 'DVP',
    AGREED_SETTLEMENT_VALUE = 3266666.66,
    EXCLUDE_FROM_NETTING = 'F',
    FOR_THIRD_PARTY = 'F',
    UNSETTLED = 'F',
    SETTLEMENT_SYS_FAILURE = 'F',
    CROSS_BORDER = 'F',
    STATUS4EYES = 'V',
    IMPORT_SOURCE = 'DB_IMPORT',
    DAILY_DELIVERY = 'F',
    STOCK_FINANCING = 'F',
    RIGHT_TO_RECOUP_LOSS = 'F',
    FULL_RECOURSE = 'F',
    OPTION_TO_VARY_SELLING_PRICE = 'F',
    FLAG_ADJUSTMENT = 'N'
WHERE CONTRACT_REFERENCE = 'CDC_FUT_00148201'
"""
try:
    cur.execute(sql, {"idx": idx})
    conn.commit()
    print("OK")
except oracledb.Error as e:
    print("FAIL", e)
conn.close()
