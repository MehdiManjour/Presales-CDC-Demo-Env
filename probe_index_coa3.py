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

print("=== ACCOUNT_CONTRACT by TABLE_NAME ===")
cur.execute(
    """
    SELECT table_name, coa_account_name, COUNT(*)
    FROM account_contract
    WHERE table_name IN ('OPTIONS','OPTION','FUTURE','FUTURES','SECURITY')
    GROUP BY table_name, coa_account_name
    ORDER BY table_name, COUNT(*) DESC
    """
)
for r in cur.fetchall():
    print(r)

print("\n=== All distinct COA for OPTIONS/FUTURE contracts in prod ===")
for table in ["OPTIONS", "FUTURE"]:
    cur.execute(
        f"""
        SELECT ac.coa_account_name, COUNT(*)
        FROM account_contract ac
        WHERE ac.table_name = :t
        GROUP BY ac.coa_account_name
        ORDER BY COUNT(*) DESC
        """,
        {"t": table},
    )
    rows = cur.fetchall()
    print(table, rows if rows else "(no rows)")

print("\n=== ACCOUNT_CONTRACT_DEF for FUTURE/OPTION contract types ===")
cur.execute(
    """
    SELECT coa_account_name, run_order, sql_expression
    FROM account_contract_def
    WHERE UPPER(sql_expression) LIKE '%FUTURE%'
       OR UPPER(sql_expression) LIKE '%OPTION%'
       OR UPPER(sql_expression) LIKE '%UNDERLYING_FAMILY%'
    ORDER BY run_order
    """
)
for r in cur.fetchall():
    print(r)

# Search GL_REC_MAPPING in 92375 for index
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92375])
try:
    cur.execute(
        """
        SELECT input_table, dimension_1, dimension_2, dimension_3, gl_account
        FROM gl_rec_mapping
        WHERE UPPER(input_table) IN ('OPTIONS','FUTURE','SECURITY')
          AND (UPPER(dimension_1) LIKE '%INDEX%'
               OR UPPER(dimension_2) LIKE '%INDEX%'
               OR UPPER(dimension_3) LIKE '%J%'
               OR UPPER(dimension_1) = 'J')
        FETCH FIRST 30 ROWS ONLY
        """
    )
    print("\n=== GL_REC_MAPPING index-related ===")
    for r in cur.fetchall():
        print(r)
except Exception as e:
    print("GL error", e)

# CDC: split options/future by underlying family
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
pk = "S00000000142"
print("\n=== CDC OPTIONS/FUTURE detail ===")
cur.execute(
    "SELECT contract_type, underlying_family, family, COUNT(*) FROM options WHERE partition_key=:pk AND contract_reference LIKE 'CDC_%' GROUP BY contract_type, underlying_family, family",
    {"pk": pk},
)
print("options", cur.fetchall())
cur.execute(
    "SELECT contract_type, underlying_family, family, COUNT(*) FROM future WHERE partition_key=:pk AND contract_reference LIKE 'CDC_%' GROUP BY contract_type, underlying_family, family",
    {"pk": pk},
)
print("future", cur.fetchall())

# Index securities - should they appear in ACCOUNT_CONTRACT as SECURITY?
cur.execute(
    "SELECT COUNT(*) FROM security WHERE partition_key=:pk AND security_family='I'",
    {"pk": pk},
)
print("index securities count", cur.fetchone()[0])

conn.close()
