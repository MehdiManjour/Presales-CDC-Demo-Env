import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

fields = [
    "CALL_PUT", "STRIKE", "EXPIRY_DATE", "PREMIUM", "CURRENCY_CODE", "LONG_SHORT",
    "CONTRACT_MARKET_VALUE", "VOLATILITY", "TRADE_DATE", "NOTIONAL_FAMILY"
]
for f in fields:
    cur.execute(
        f"""
        SELECT COUNT(*) FROM OPTIONS
        WHERE {f} IS NULL
        """
    )
    print(f"{f} null:", cur.fetchone()[0])

cur.execute("SELECT CONTRACT_TYPE, COUNT(*) FROM OPTIONS GROUP BY CONTRACT_TYPE")
print("contract types:", cur.fetchall())

conn.close()
