import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute(
    """
    SELECT COUNT(*) FROM ACCOUNT
    WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
      AND RATE_TYPE = 'FLOATING'
      AND is_valid_tenor(tenor) <> 'T'
    """
)
print("Invalid tenors:", cur.fetchone()[0])

cur.execute(
    """
    SELECT COUNT(*) FROM ACCOUNT
    WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
      AND RATE_TYPE = 'FLOATING'
      AND (first_fixing_date < value_date
           OR first_fixing_date > nvl(truncation_date, add_months(value_date, 1200)))
    """
)
print("CHK_038 violations:", cur.fetchone()[0])

cur.execute(
    """
    SELECT COUNT(*) FROM ACCOUNT a
    WHERE a.ACCOUNT_REFERENCE LIKE 'CDC_%'
      AND a.RATE_TYPE = 'FLOATING'
      AND NOT EXISTS (
        SELECT 1 FROM mkt_ir_curve m
        WHERE m.curve_name = a.curve_name AND m.ccy_code = a.currency
      )
    """
)
print("Curve/currency FK violations:", cur.fetchone()[0])

cur.execute(
    """
    SELECT RATE_TYPE, TENOR, COUNT(*) FROM ACCOUNT
    WHERE ACCOUNT_REFERENCE LIKE 'CDC_%' AND RATE_TYPE = 'FLOATING'
    GROUP BY RATE_TYPE, TENOR
    """
)
print("Floating tenors:", cur.fetchall())

conn.close()
