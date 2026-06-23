import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(
    user=o["username"],
    password=o["password"],
    host=o["host"],
    port=o["port"],
    service_name=o["service_name"],
)
cur = conn.cursor()

cur.execute("SELECT * FROM PARAMETERS WHERE ROWNUM <= 5")
cols = [d[0] for d in cur.description]
print("PARAMETERS cols:", cols)
for row in cur.fetchall():
    print(dict(zip(cols, row)))

for term in ["APP_DIR", "APP DIR", "IMPORT", "DIRECTORY"]:
    cur.execute(
        """
        SELECT * FROM PARAMETERS
        WHERE UPPER(DESCRIPTION) LIKE :t OR UPPER(DATA_USED) LIKE :t2
        FETCH FIRST 10 ROWS ONLY
        """,
        {"t": f"%{term}%", "t2": f"%{term}%"},
    )
    rows = cur.fetchall()
    if rows:
        print(f"\n=== match {term} ===")
        for row in rows:
            print(dict(zip(cols, row)))

# sys_context
for ctx in ["RAY_RCO_SI", "USER", "RAY"]:
    try:
        cur.execute("SELECT SYS_CONTEXT(:ns, 'APP_DIR') FROM DUAL", {"ns": ctx})
        print(f"SYS_CONTEXT {ctx} APP_DIR:", cur.fetchone())
    except Exception as e:
        print(f"SYS_CONTEXT {ctx} err:", e)

conn.close()
