import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92375])

for t in ["TENOR", "YIELD_CURVE", "CURVE", "CURVES"]:
    try:
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        print(t, cur.fetchone()[0])
    except Exception as e:
        print(t, "N/A")

cur.execute(
    """
    SELECT TABLE_NAME FROM USER_TABLES
    WHERE TABLE_NAME LIKE '%CURVE%' OR TABLE_NAME LIKE '%TENOR%'
    ORDER BY 1
    """
)
print("tables", [r[0] for r in cur.fetchall()])

cur.execute("SELECT * FROM TENOR WHERE ROWNUM <= 10")
cols = [d[0] for d in cur.description]
print("tenor cols", cols)
for r in cur.fetchall():
    print(dict(zip(cols, r)))

# Courbe_EUR used in CDC loandepo
cur.execute(
    """
    SELECT DISTINCT CURVE_NAME FROM LOANDEPO
    WHERE CURVE_NAME IS NOT NULL
    FETCH FIRST 10 ROWS ONLY
    """
)
print("loandepo curves", cur.fetchall())

cur.execute(
    """
    SELECT ACCOUNT_TYPE, COUNT(*) FROM ACCOUNT
    WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
    GROUP BY ACCOUNT_TYPE
    """
)
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute(
    """
    SELECT ACCOUNT_TYPE, COUNT(*) FROM ACCOUNT
    WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
    GROUP BY ACCOUNT_TYPE
    """
)
print("cdc account types", cur.fetchall())

conn.close()
