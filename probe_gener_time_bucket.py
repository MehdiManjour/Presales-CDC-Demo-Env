import json
from pathlib import Path
import oracledb

cfg = json.loads(Path(r"C:\Tools\rfo-mcp-0.6\config.json").read_text())
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute(
    """
    SELECT constraint_name, constraint_type, search_condition
    FROM user_constraints
    WHERE table_name = 'GENER_TIME_BUCKET'
    ORDER BY constraint_type, constraint_name
    """
)
print("Constraints:")
for r in cur.fetchall():
    print(r)

cur.execute(
    """
    SELECT cols.column_name, cons.constraint_name, cons.constraint_type
    FROM user_constraints cons
    JOIN user_cons_columns cols ON cons.constraint_name = cols.constraint_name
    WHERE cons.table_name = 'GENER_TIME_BUCKET'
      AND cons.constraint_type IN ('P', 'U')
    ORDER BY cons.constraint_name, cols.position
    """
)
print("\nPK/UK columns:")
for r in cur.fetchall():
    print(r)

conn.close()
