import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92367])
cur.execute(
    """
    SELECT ACCOUNT_TYPE, MIN(INTEREST_RATE), MAX(INTEREST_RATE), ROUND(AVG(INTEREST_RATE),2), COUNT(*)
    FROM ACCOUNT WHERE INTEREST_RATE IS NOT NULL
    GROUP BY ACCOUNT_TYPE
  """
)
print("92367 rates by type:", cur.fetchall())

# Verify Courbe_EUR exists for curve FK
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute("SELECT COUNT(*) FROM YIELD_CURVE WHERE NAME = 'Courbe_EUR'")
print("Courbe_EUR in ctx 92382:", cur.fetchone()[0])

# Count CDC accounts
cur.execute("SELECT COUNT(*) FROM ACCOUNT WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'")
print("CDC count:", cur.fetchone()[0])

cur.execute(
    """
    SELECT RATE_TYPE, COUNT(*) FROM ACCOUNT WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
    GROUP BY RATE_TYPE
    """
)
print("Current rate types:", cur.fetchall())

conn.close()
