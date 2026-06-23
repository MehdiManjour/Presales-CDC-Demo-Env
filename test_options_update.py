"""Test single OPTIONS row update against triggers."""
import json
import oracledb
from datetime import datetime

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

UPDATE = """
UPDATE OPTIONS SET
    CURRENCY_CODE = 'EUR',
    LONG_SHORT = 'L',
    CALL_PUT = 'C',
    STRIKE = 4800,
    EXPIRY_DATE = TO_DATE('20250630','YYYYMMDD'),
    FUTURE_DELIVERY_DATE = TO_DATE('20250630','YYYYMMDD'),
    PREMIUM = 0.025,
    PREMIUM_CURRENCY = 'EUR',
    VOLATILITY = 0.18,
    CONTRACT_MARKET_VALUE = ROUND(NOMINAL_POSITION * 0.025, 2),
    DISCOUNT_FACTOR = 0.985,
    EXCHANGE_CODE = '1000000',
    DISCOUNT_CURVE_NAME = 'Courbe_EUR',
    LIQ_STLM = 'K',
    EXCLUDE_FROM_NETTING = 'F',
    FOR_THIRD_PARTY = 'F',
    UNSETTLED = 'F',
    DELIVERY_TYPE = 'DVP',
    SETTLEMENT_SYS_FAILURE = 'F',
    CROSS_BORDER = 'F',
    STATUS4EYES = 'V',
    IMPORT_SOURCE = 'DB_IMPORT',
    DAILY_DELIVERY = 'F',
    OPTION_NATURE = 'E',
    CONTRACT_TYPE = 'OPTION'
WHERE CONTRACT_REFERENCE = 'CDC_OPT_00139201'
"""

try:
    cur.execute(UPDATE)
    conn.commit()
    print("OK single row update")
except oracledb.Error as e:
    print("FAIL:", e)

conn.close()
