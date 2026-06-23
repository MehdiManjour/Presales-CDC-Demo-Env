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
cur.execute(
    """
    SELECT DISTINCT ccy_code, curve_name
    FROM mkt_ir_curve
    WHERE curve_name LIKE 'Courbe_%'
    ORDER BY 1, 2
    """
)
for row in cur.fetchall():
    print(row)
conn.close()
