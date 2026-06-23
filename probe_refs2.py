import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute("SELECT BOOK_CODE, COUNT(*) FROM LOANDEPO GROUP BY BOOK_CODE ORDER BY COUNT(*) DESC FETCH FIRST 10 ROWS ONLY")
print("loandepo books", cur.fetchall())
cur.execute("SELECT BOOK_CODE, COUNT(*) FROM ACCOUNT GROUP BY BOOK_CODE ORDER BY COUNT(*) DESC FETCH FIRST 10 ROWS ONLY")
print("account books", cur.fetchall())
cur.execute("SELECT DISTINCT COUNTERPARTY_CODE FROM LOANDEPO WHERE COUNTERPARTY_CODE IS NOT NULL FETCH FIRST 20 ROWS ONLY")
print("counterparties", [r[0] for r in cur.fetchall()])
cur.execute("SELECT DISTINCT ISSUER_CODE FROM SECURITY WHERE ISSUER_CODE IS NOT NULL FETCH FIRST 20 ROWS ONLY")
print("issuers", [r[0] for r in cur.fetchall()])

# contract types for deposits/loans
cur.execute("SELECT CONTRACT_TYPE, COUNT(*) FROM LOANDEPO GROUP BY CONTRACT_TYPE ORDER BY COUNT(*) DESC FETCH FIRST 15 ROWS ONLY")
print("loandepo types", cur.fetchall())
cur.execute("SELECT ACCOUNT_TYPE, COUNT(*) FROM ACCOUNT GROUP BY ACCOUNT_TYPE ORDER BY COUNT(*) DESC FETCH FIRST 15 ROWS ONLY")
print("account types", cur.fetchall())

# asset liability
cur.execute("SELECT ASSET_LIABILITY, COUNT(*) FROM LOANDEPO WHERE ASSET_LIABILITY IS NOT NULL GROUP BY ASSET_LIABILITY")
print("ld al", cur.fetchall())

conn.close()
