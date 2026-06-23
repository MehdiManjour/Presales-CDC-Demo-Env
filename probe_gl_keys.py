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
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92375])
for t, d in [
    ("ACCOUNT", "P5131000"),
    ("LOANDEPO", "P5131000"),
    ("REPO", "P9411000"),
    ("REPO", "P5151000"),
    ("FOREX", "A5100100"),
    ("SWAP", "A5100100"),
]:
    cur.execute(
        """
        SELECT input_table, dimension_1, gl_account_code, gl_amount_type
        FROM gl_rec_mapping WHERE input_table = :t AND dimension_1 = :d
        """,
        {"t": t, "d": d},
    )
    print(t, d, cur.fetchall())

cur.execute(
    "SELECT dimension_1, gl_account_code, gl_amount_type FROM gl_rec_mapping WHERE input_table='REPO' ORDER BY dimension_1"
)
print("REPO mappings:")
for row in cur.fetchall():
    print(row)

cur.execute(
    "SELECT dimension_1, gl_account_code FROM gl_rec_mapping WHERE input_table='FOREX'"
)
print("FOREX mappings:", cur.fetchall())

cur.execute(
    "SELECT dimension_1, gl_account_code FROM gl_rec_mapping WHERE input_table='SWAP'"
)
print("SWAP mappings:", cur.fetchall())

conn.close()
