import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

for col in ["CAPITALIZATION_RATE", "FIXING_RULE", "RESET_FREQUENCY", "FIRST_FIXING_DATE",
            "FIXING_CURRENT_VALUE", "MKT_SPREAD", "MULT_SPREAD", "TRUNCATION_DATE"]:
    cur.execute(
        f"SELECT {col}, COUNT(*) FROM ACCOUNT WHERE ACCOUNT_REFERENCE LIKE 'CDC_%' GROUP BY {col} FETCH FIRST 5 ROWS ONLY"
    )
    rows = cur.fetchall()
    if rows:
        print(col, rows[:3])

# Check if Courbe_EUR exists in MKT_IR_CURVE for partition
cur.execute("SELECT COUNT(*) FROM MKT_IR_CURVE WHERE CURVE_NAME LIKE '%EUR%' OR CURVE_NAME LIKE 'Courbe%'")
print("eur curves count", cur.fetchone()[0])
cur.execute("SELECT DISTINCT CURVE_NAME FROM MKT_IR_CURVE FETCH FIRST 15 ROWS ONLY")
print("curves", [r[0] for r in cur.fetchall()])

cur.execute("SELECT NAME FROM TENOR WHERE NAME IN ('3M','6M','1M','12M','000D000M001Y') FETCH FIRST 10 ROWS ONLY")
print("tenors", [r[0] for r in cur.fetchall()])

# FK on curve_name
cur.execute(
    """
    SELECT CONSTRAINT_NAME, PARENT_TABLE_NAME, CHILD_COLUMNS, PARENT_COLUMNS, SOURCE
    FROM TABLE_CONSTRAINTS
    WHERE TABLE_NAME='ACCOUNT' AND CONSTRAINT_TYPE='R'
      AND (UPPER(CHILD_COLUMNS) LIKE '%CURVE%' OR UPPER(CHILD_COLUMNS) LIKE '%TENOR%')
    """
)
print("FK", cur.fetchall())

conn.close()
