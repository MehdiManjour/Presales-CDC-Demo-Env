import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

# Valid tenors via is_valid_tenor
for t in ["3M", "6M", "1M", "12M", "000D000M001Y", "000D000M003M", "000D003M000Y"]:
    cur.execute("SELECT is_valid_tenor(:t) FROM dual", {"t": t})
    print(t, cur.fetchone()[0])

# LOANDEPO floating samples from other context
for ctx in [92375, 92367]:
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [ctx])
    cur.execute(
        """
        SELECT RATE_TYPE, INTEREST_RATE, CURVE_NAME, TENOR, FIXING_RULE,
               RESET_FREQUENCY, FIRST_FIXING_DATE, MKT_SPREAD
        FROM LOANDEPO WHERE RATE_TYPE='FLOATING' AND CURVE_NAME IS NOT NULL
        FETCH FIRST 3 ROWS ONLY
        """
    )
    rows = cur.fetchall()
    if rows:
        print(f"\nLOANDEPO ctx {ctx} FLOATING:", rows)

# SWAP floating in 92382
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute(
    """
    SELECT PAY_RATE_TYPE, PAY_CURVE_NAME, PAY_TENOR, PAY_FIXING_RULE,
           PAY_RESET_FREQUENCY, PAY_FIRST_FIXING_DATE, PAY_MKT_SPREAD
    FROM SWAP WHERE PAY_RATE_TYPE='FLOATING' FETCH FIRST 2 ROWS ONLY
    """
)
print("\nSWAP pay floating:", cur.fetchall())

# Interest rate ranges by account type in CDC
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute(
    """
    SELECT ACCOUNT_TYPE, COUNT(*), MIN(VALUE_DATE), MAX(VALUE_DATE)
    FROM ACCOUNT WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
    GROUP BY ACCOUNT_TYPE
    """
)
print("\nCDC account types:", cur.fetchall())

cur.execute(
    """
    SELECT ACCOUNT_TYPE, INTEREST_RATE, CAPITALIZATION_RATE, PERIODICITY,
           ACCRUAL_BASIS, PAY_DAY_CONVENTION, CALC_DAY_CONVENTION,
           DISCOUNT_CURVE_NAME, FIRST_COUPON_DATE, VALUE_DATE
    FROM ACCOUNT WHERE ACCOUNT_REFERENCE LIKE 'CDC_%' AND ROWNUM <= 1
    """
)
cols = [d[0] for d in cur.description]
row = cur.fetchone()
print("\nCDC sample fields:")
for c, v in zip(cols, row):
    print(f"  {c}: {v}")

conn.close()
