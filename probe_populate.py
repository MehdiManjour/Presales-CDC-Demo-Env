"""Probe reference data and template rows for CDC population."""
import json
from collections import defaultdict

import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(
    user=o["username"],
    password=o["password"],
    host=o["host"],
    port=o["port"],
    service_name=o["service_name"],
)
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

# books
cur.execute("SELECT * FROM DEAL_BOOK FETCH FIRST 3 ROWS ONLY")
cols = [d[0] for d in cur.description]
print("deal_book cols", cols)
print("sample books", [dict(zip(cols, r)) for r in cur.fetchall()])

# template rows - one per product
queries = {
    "sec_b": "SELECT * FROM SECURITY WHERE SECURITY_FAMILY='B' AND ROWNUM=1",
    "sec_e": "SELECT * FROM SECURITY WHERE SECURITY_FAMILY='E' AND ROWNUM=1",
    "sp": "SELECT * FROM SECURITY_POSITIONS WHERE ROWNUM=1",
    "loandepo": "SELECT * FROM LOANDEPO WHERE ROWNUM=1",
    "account": "SELECT * FROM ACCOUNT WHERE ROWNUM=1",
    "repo": "SELECT * FROM REPO WHERE ROWNUM=1",
    "swap": "SELECT * FROM SWAP WHERE ROWNUM=1",
    "forex": "SELECT * FROM FOREX WHERE ROWNUM=1",
}
templates = {}
for k, q in queries.items():
    cur.execute(q)
    cols = [d[0] for d in cur.description]
    row = cur.fetchone()
    if row:
        templates[k] = dict(zip(cols, row))

# key amount columns
for table, amount_cols in {
    "SECURITY_POSITIONS": ["OUTSTANDING_BALANCE", "NOMINAL", "QUANTITY", "POSITION_AMOUNT"],
    "LOANDEPO": ["OUTSTANDING_BALANCE", "ORIGINAL_PRINCIPAL", "NOMINAL"],
    "ACCOUNT": ["OUTSTANDING_BALANCE", "ORIGINAL_PRINCIPAL", "NOMINAL"],
    "REPO": ["OUTSTANDING_BALANCE", "NOMINAL", "REPO_AMOUNT"],
    "SWAP": ["OUTSTANDING_BALANCE", "NOMINAL"],
    "FOREX": ["OUTSTANDING_BALANCE", "NOMINAL", "FOREX_AMOUNT"],
}.items():
    cur.execute(
        """
        SELECT COLUMN_NAME FROM TABLE_COLUMNS
        WHERE TABLE_NAME = :t
          AND (COLUMN_NAME LIKE '%BAL%' OR COLUMN_NAME LIKE '%NOM%' OR COLUMN_NAME LIKE '%AMOUNT%')
        ORDER BY COLUMN_ID
        """,
        {"t": table},
    )
    print(table, "amount-like cols", [r[0] for r in cur.fetchall()][:20])

# check constraints with IS NOT NULL on key tables
for t in ["SECURITY", "SECURITY_POSITIONS", "LOANDEPO", "ACCOUNT", "REPO", "SWAP", "FOREX"]:
    cur.execute(
        """
        SELECT CONSTRAINT_NAME, SOURCE FROM TABLE_CONSTRAINTS
        WHERE TABLE_NAME=:t AND CONSTRAINT_TYPE='C'
          AND UPPER(SOURCE) LIKE '%NOT NULL%'
        FETCH FIRST 15 ROWS ONLY
        """,
        {"t": t},
    )
    rows = cur.fetchall()
    print(f"\n{t} NOT NULL constraints ({len(rows)} shown):")
    for r in rows[:8]:
        print(" ", r[0], (r[1] or "")[:120])

# sample entity and issuer
if templates.get("sec_b"):
    print("\nissuer", templates["sec_b"].get("ISSUER_CODE"))
if templates.get("loandepo"):
    print("loandepo entity", templates["loandepo"].get("ENTITY_CODE"), "book", templates["loandepo"].get("BOOK_CODE"))
    print("loandepo balance", templates["loandepo"].get("OUTSTANDING_BALANCE"))

import pickle
from pathlib import Path
Path(r"C:\Users\MehdiManjour\cdc-contract-db\probe_templates.pkl").write_bytes(
    pickle.dumps({"templates": templates, "context_pk": "S00000000141", "security_pk": "S00000000142"})
)
print("\nsaved templates", list(templates.keys()))
conn.close()
