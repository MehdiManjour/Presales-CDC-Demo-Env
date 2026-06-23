import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

for t in ["LOANDEPO", "ACCOUNT"]:
    cur.execute(
        """
        SELECT column_name, data_type, data_length, char_length
        FROM user_tab_columns
        WHERE table_name = :t
          AND column_name IN ('CONTRACT_REFERENCE', 'ACCOUNT_REFERENCE', 'IMPORT_SOURCE')
        """,
        {"t": t},
    )
    print(t, cur.fetchall())

cur.callproc("PACK_DDL.ACTIVATE_ALL_TRIGGERS", ["LOANDEPO", "N"])
cur.execute(
    """
    SELECT trigger_name, status FROM user_triggers
    WHERE table_name = 'LOANDEPO' AND trigger_name LIKE 'TRI%'
    """
)
print("loandepo triggers", cur.fetchall())

# try single insert minimal
cur.execute("SELECT * FROM LOANDEPO WHERE ROWNUM = 1")
cols = [d[0] for d in cur.description]
row = cur.fetchone()
sample = dict(zip(cols, row))
sample["CONTRACT_REFERENCE"] = "CDC_TEST_001"
sample["BOOK_CODE"] = "MM_DB1"
sample["IMPORT_SOURCE"] = "DB_IMPORT"
if "NOMINAL" in sample:
    sample["NOMINAL"] = 1000

bind_cols = list(sample.keys())
sql = f"INSERT INTO LOANDEPO ({', '.join(bind_cols)}) VALUES ({', '.join(':'+c for c in bind_cols)})"
try:
    cur.execute(sql, sample)
    print("single insert ok")
    conn.rollback()
except Exception as e:
    print("single insert failed", e)

conn.close()
