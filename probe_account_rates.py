import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

# rate/interest constraints
cur.execute(
    """
    SELECT CONSTRAINT_NAME, CONSTRAINT_TYPE, SOURCE
    FROM TABLE_CONSTRAINTS
    WHERE TABLE_NAME = 'ACCOUNT'
      AND (UPPER(SOURCE) LIKE '%RATE%' OR UPPER(SOURCE) LIKE '%INTEREST%'
           OR UPPER(CONSTRAINT_NAME) LIKE '%RATE%' OR UPPER(CONSTRAINT_NAME) LIKE '%INTEREST%')
    ORDER BY CONSTRAINT_NAME
    """
)
print("=== RATE/INTEREST CONSTRAINTS ===")
for r in cur.fetchall():
    print(r[0], r[1], (r[2] or "")[:200])

# column metadata
cur.execute(
    """
    SELECT COLUMN_NAME, DATA_TYPE, NULLABLE, COLUMN_DESC
    FROM TABLE_COLUMNS
    WHERE TABLE_NAME = 'ACCOUNT'
      AND COLUMN_NAME IN ('RATE_TYPE', 'INTEREST_RATE', 'FIXING_RULE', 'ACCRUALS',
                          'RATE', 'TENOR', 'CURVE_NAME', 'FIXING_PERIODICITY')
    ORDER BY COLUMN_ID
    """
)
print("\n=== COLUMN META ===")
for r in cur.fetchall():
    print(r)

# current distribution CDC accounts
cur.execute(
    """
    SELECT RATE_TYPE, COUNT(*), MIN(INTEREST_RATE), MAX(INTEREST_RATE), AVG(INTEREST_RATE)
    FROM ACCOUNT
    WHERE ACCOUNT_REFERENCE LIKE 'CDC_%' AND BOOK_CODE = 'MM_DB1'
    GROUP BY RATE_TYPE
  """
)
print("\n=== CURRENT CDC DISTRIBUTION ===")
for r in cur.fetchall():
    print(r)

cur.execute("SELECT COUNT(*) FROM ACCOUNT WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'")
print("total CDC", cur.fetchone()[0])

# sample valid FLOATING rows from existing data
cur.execute(
    """
    SELECT RATE_TYPE, INTEREST_RATE, FIXING_RULE, ACCRUALS, RATE, TENOR
    FROM ACCOUNT
    WHERE RATE_TYPE = 'FLOATING' AND INTEREST_RATE IS NOT NULL AND ROWNUM <= 3
    """
)
print("\n=== SAMPLE FLOATING ===")
for r in cur.fetchall():
    print(r)

cur.execute(
    """
    SELECT RATE_TYPE, INTEREST_RATE, FIXING_RULE, ACCRUALS, RATE
    FROM ACCOUNT
    WHERE RATE_TYPE = 'FIXED' AND INTEREST_RATE IS NOT NULL AND INTEREST_RATE > 0 AND ROWNUM <= 3
    """
)
print("\n=== SAMPLE FIXED ===")
for r in cur.fetchall():
    print(r)

conn.close()
