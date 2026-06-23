import json
from pathlib import Path
import oracledb

cfg = json.loads(Path(r"C:\Tools\rfo-mcp-0.6\config.json").read_text())
o = cfg["oracle"]
conn = oracledb.connect(
    user=o["username"], password=o["password"],
    host=o["host"], port=o["port"], service_name=o["service_name"],
)
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
cur.execute("SELECT COUNT(*) FROM FOREX WHERE CONTRACT_REFERENCE LIKE 'CDC_%'")
print("existing_cdc", cur.fetchone()[0])
cur.execute(
    "SELECT ct_code_user FROM contract_types WHERE contract_category='FOREX' AND ROWNUM <= 10"
)
print("types", cur.fetchall())
cur.execute(
    """
    SELECT constraint_id, constraint_name, source
    FROM table_constraints
    WHERE table_name='FOREX' AND constraint_name LIKE 'CHK_FOREX_%'
      AND source LIKE '%is_spot%'
    """
)
for row in cur.fetchall():
    print(row)
conn.close()
