import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute("SELECT REPORTING_DATE FROM CONTEXTS WHERE CONTEXT_ID = 92382")
print("reporting date:", cur.fetchone()[0])

cur.execute("SELECT SYS_CONTEXT('RAY_RCO_SI','RD') FROM DUAL")
print("RD context:", cur.fetchone()[0])

cur.execute("SELECT SYS_CONTEXT('RAY_RCO_SI','MIN_DATE'), SYS_CONTEXT('RAY_RCO_SI','MAX_DATE') FROM DUAL")
print("min/max date:", cur.fetchone())

# Index options in any context
cur.execute(
    """
    SELECT CONTRACT_TYPE, EXCHANGE_CODE, DISCOUNT_CURVE_NAME, LIQ_STLM, DELIVERY_TYPE,
           UNSETTLED, EXCLUDE_FROM_NETTING, FOR_THIRD_PARTY, CROSS_BORDER,
           SETTLEMENT_SYS_FAILURE, STATUS4EYES, PREMIUM_CURRENCY, VOLATILITY_TYPE,
           DEAL_STATUS, IMPORT_SOURCE, FAMILY, DAILY_DELIVERY, OPTION_NATURE
    FROM OPTIONS WHERE UNDERLYING_FAMILY = 'J' AND ROWNUM <= 3
    """
)
print("J options ref:", cur.fetchall())

cur.execute("SELECT CURVE_NAME FROM MKT_IR_CURVE WHERE CCY_CODE='EUR' FETCH FIRST 10 ROWS ONLY")
print("EUR curves:", cur.fetchall())

cur.execute(
    """
    SELECT ENTITY_CODE, ENTITY_NAME FROM ENTITY
    WHERE ENTITY_CODE IN (SELECT EXCHANGE_CODE FROM OPTIONS WHERE EXCHANGE_CODE IS NOT NULL AND ROWNUM <= 1)
    OR ROWNUM <= 5
    """
)
# find exchange used in swaps in same context
cur.execute(
    """
    SELECT DISTINCT EXCHANGE_CODE FROM SWAP WHERE EXCHANGE_CODE IS NOT NULL FETCH FIRST 5 ROWS ONLY
    """
)
print("swap exchanges:", cur.fetchall())

cur.execute(
    """
    SELECT o.EXCHANGE_CODE, COUNT(*) FROM OPTIONS o
    WHERE o.EXCHANGE_CODE IS NOT NULL
    GROUP BY o.EXCHANGE_CODE FETCH FIRST 5 ROWS ONLY
    """
)
print("option exchanges global:", cur.fetchall())

# Issuer from index securities
cur.execute(
    """
    SELECT DISTINCT ISSUER_CODE FROM SECURITY WHERE SECURITY_FAMILY='I' AND ROWNUM <= 5
    """
)
print("index issuers:", cur.fetchall())

conn.close()
