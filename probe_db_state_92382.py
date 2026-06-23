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
param = "S00000000141"

checks = [
    ("security I", "SELECT COUNT(*) FROM security WHERE partition_key=:pk AND security_family='I'"),
    ("security CDC_IDX E", "SELECT COUNT(*) FROM security WHERE partition_key=:pk AND security_reference LIKE 'CDC_IDX%' AND security_family='E'"),
    ("options J", "SELECT COUNT(*) FROM options WHERE partition_key=:pk AND underlying_family='J'"),
    ("options E", "SELECT COUNT(*) FROM options WHERE partition_key=:pk AND underlying_family='E'"),
    ("future J", "SELECT COUNT(*) FROM future WHERE partition_key=:pk AND underlying_family='J'"),
    ("future E", "SELECT COUNT(*) FROM future WHERE partition_key=:pk AND underlying_family='E'"),
    ("CDC_SET", "SELECT COUNT(*) FROM account_set WHERE account_set_name='CDC_SET'"),
    ("CDC_SET items", "SELECT COUNT(*) FROM account_set_item WHERE account_set_id=8657457196564999"),
    ("CDC account_contract", "SELECT COUNT(*) FROM account_contract WHERE partition_key=:p AND partition_key_data=:pk"),
]
for label, sql in checks:
    binds = {"pk": pk}
    if ":p" in sql:
        binds["p"] = param
    cur.execute(sql, binds)
    print(label, cur.fetchone()[0])

conn.close()
