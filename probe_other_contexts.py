import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])

for ctx in [91520, 92367, 92375, 1]:
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [ctx])
    cur.execute("SELECT COUNT(*) FROM ACCOUNT")
    total = cur.fetchone()[0]
    cur.execute(
        """
        SELECT RATE_TYPE, COUNT(*) FROM ACCOUNT
        WHERE RATE_TYPE IS NOT NULL GROUP BY RATE_TYPE
        """
    )
    dist = cur.fetchall()
    if total > 0:
        print(f"context {ctx}: total={total}, rate_types={dist}")
        cur.execute(
            """
            SELECT RATE_TYPE, INTEREST_RATE, CURVE_NAME, TENOR, FIXING_RULE, VALUE_DATE, FIRST_FIXING_DATE
            FROM ACCOUNT WHERE RATE_TYPE='FLOATING' AND CURVE_NAME IS NOT NULL
            FETCH FIRST 2 ROWS ONLY
            """
        )
        fl = cur.fetchall()
        if fl:
            print("  floating sample", fl)
        cur.execute(
            """
            SELECT RATE_TYPE, INTEREST_RATE, CURVE_NAME, TENOR
            FROM ACCOUNT WHERE RATE_TYPE='FIXED' AND INTEREST_RATE > 0
            FETCH FIRST 2 ROWS ONLY
            """
        )
        fx = cur.fetchall()
        if fx:
            print("  fixed sample", fx)

conn.close()
