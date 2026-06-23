import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()

for name in [
    "PACK_BATCH.RECHECK_ROW",
    "PACK_BATCH.RECHECK_RECORD",
    "PACK_BATCH.CHECK_TABLE",
    "PACK_DQ.CHECK_TABLE",
]:
    try:
        cur.execute(
            """
            SELECT COUNT(*) FROM all_arguments
            WHERE object_name = :pkg AND package_name = 'PACK_BATCH'
            """,
            {"pkg": name.split(".")[1]},
        )
    except Exception:
        pass

cur.execute(
    """
    SELECT object_name, procedure_name
    FROM all_procedures
    WHERE owner = 'RAY_RCO_SI' AND object_name LIKE 'PACK%'
    AND procedure_name LIKE '%RECHECK%'
    ORDER BY object_name, procedure_name
    """
)
print("recheck procs:")
for r in cur.fetchall():
    print(r)

conn.close()
