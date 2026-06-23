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
for col in [
    "CHECK_ERROR_STATUS",
    "CHECK_ERROR_STATUS_V",
    "CHECK_ERROR_STATUS_B",
    "CHECK_ERROR_STATUS_M",
]:
    cur.execute(
        f"SELECT COUNT(*) FROM FOREX WHERE CONTRACT_REFERENCE LIKE 'CDC_%' "
        f"AND NVL({col}, '0') <> '0'"
    )
    print(col, cur.fetchone()[0])
cur.execute(
    "SELECT COUNT(*), SUM(PURCHASE_CCY_NOMINAL) FROM FOREX WHERE CONTRACT_REFERENCE LIKE 'CDC_%'"
)
print("totals", cur.fetchone())
conn.close()
