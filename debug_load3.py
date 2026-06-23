import csv
import json
import oracledb
from pathlib import Path

from load_loandepo_account import parse_value, read_csv_rows

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

for stmt in [
    "ALTER TABLE LOANDEPO DISABLE ALL TRIGGERS",
    "ALTER TABLE ACCOUNT DISABLE ALL TRIGGERS",
]:
    cur.execute(stmt)
conn.commit()

cols, rows = read_csv_rows(Path(r"C:\Users\MehdiManjour\cdc-contract-db\data\LOANDEPO.csv"))
row = rows[0]
sql = f"INSERT INTO LOANDEPO ({', '.join(cols)}) VALUES ({', '.join(':'+c for c in cols)})"
try:
    cur.execute(sql, row)
    conn.commit()
    print("inserted", row["CONTRACT_REFERENCE"])
except Exception as e:
    print("failed", e)
    conn.rollback()

cur.execute("SELECT COUNT(*) FROM LOANDEPO WHERE CONTRACT_REFERENCE LIKE 'CDC_%'")
print("count", cur.fetchone()[0])

for stmt in [
    "ALTER TABLE LOANDEPO ENABLE ALL TRIGGERS",
    "ALTER TABLE ACCOUNT ENABLE ALL TRIGGERS",
]:
    cur.execute(stmt)
conn.commit()
conn.close()
