import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()

for ctx in [92382, 92375, 92367]:
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [ctx])
    cur.execute(
        """
        SELECT COUNT(*) FROM OPTIONS
        WHERE NOMINAL_POSITION IS NOT NULL AND NOMINAL_POSITION <> 0
        """
    )
    n = cur.fetchone()[0]
    if n:
        cur.execute(
            """
            SELECT CONTRACT_TYPE, UNDERLYING_FAMILY,
                   ROUND(MIN(NOMINAL_POSITION),2), ROUND(MAX(NOMINAL_POSITION),2), ROUND(AVG(NOMINAL_POSITION),2), COUNT(*)
            FROM OPTIONS WHERE NOMINAL_POSITION IS NOT NULL AND NOMINAL_POSITION <> 0
            GROUP BY CONTRACT_TYPE, UNDERLYING_FAMILY
            """
        )
        print(f"ctx {ctx}:", cur.fetchall())

cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute(
    """
    SELECT CHECK_ERROR_NUMBER, COUNT(*) FROM OPTIONS
    WHERE CHECK_ERROR_NUMBER IS NOT NULL
    GROUP BY CHECK_ERROR_NUMBER
    """
)
print("Check errors 92382:", cur.fetchall())

# population target notionals from manifest
import pathlib
p = pathlib.Path(r"C:\Users\MehdiManjour\cdc-contract-db\data\population_summary.json")
if p.exists():
    d = json.loads(p.read_text())
    for k, v in d.items():
        if 'option' in str(k).lower() or k == 'products':
            print(k, v)

conn.close()
