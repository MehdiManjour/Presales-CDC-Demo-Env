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
pk = "S00000000142"
for t in ["security_positions", "repo", "swap"]:
    cur.execute(
        f"SELECT import_source, COUNT(*) FROM {t} WHERE partition_key=:pk GROUP BY import_source",
        {"pk": pk},
    )
    print(t, cur.fetchall())
conn.close()
