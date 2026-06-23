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

print("=== COA nodes in chart (if COA table exists) ===")
for table in ["COA", "COA_NODE", "CHART_OF_ACCOUNT", "GL_COA"]:
    cur.execute(
        "SELECT COUNT(*) FROM user_tables WHERE table_name = :t", {"t": table}
    )
    if cur.fetchone()[0]:
        cur.execute(f"SELECT * FROM {table} FETCH FIRST 3 ROWS ONLY")
        print(table, [d[0] for d in cur.description])

print("\n=== ACCOUNT_CONTRACT_DEF: LORI ===")
cur.execute(
    """
    SELECT coa_account_name, run_order, sql_expression
    FROM account_contract_def
    WHERE UPPER(coa_account_name) LIKE '%LORI%'
       OR UPPER(sql_expression) LIKE '%MKTFACCTLORO%'
    ORDER BY run_order
    """
)
for row in cur.fetchall():
    print(row)

print("\n=== ACCOUNT_CONTRACT_DEF: OPTION / FUTURE / DERIVE ===")
cur.execute(
    """
    SELECT coa_account_name, run_order, sql_expression
    FROM account_contract_def
    WHERE UPPER(coa_account_name) LIKE '%OPTION%'
       OR UPPER(coa_account_name) LIKE '%FUTURE%'
       OR UPPER(coa_account_name) LIKE '%DERIV%'
       OR UPPER(sql_expression) LIKE '%OPTION%'
       OR UPPER(sql_expression) LIKE '%FUTURE%'
    ORDER BY run_order, coa_account_name
    """
)
for row in cur.fetchall():
    print(row)

print("\n=== ACCOUNT_CONTRACT: MKTFACCTLORO mapping in prod ===")
cur.execute(
    """
    SELECT coa_account_name, COUNT(*)
    FROM account_contract ac
    JOIN account a ON a.account_reference = ac.contract_ref
    WHERE ac.table_name = 'ACCOUNT'
      AND a.account_type = 'MKTFACCTLORO'
    GROUP BY coa_account_name
    ORDER BY COUNT(*) DESC
  FETCH FIRST 10 ROWS ONLY
    """
)
for row in cur.fetchall():
    print(row)

print("\n=== ACCOUNT_CONTRACT: OPTIONS table ===")
cur.execute(
    """
    SELECT coa_account_name, COUNT(*)
    FROM account_contract
    WHERE table_name IN ('OPTIONS', 'OPTION', 'FUTURE')
    GROUP BY coa_account_name
    ORDER BY COUNT(*) DESC
    """
)
for row in cur.fetchall():
    print(row)

print("\n=== Distinct COA_ACCOUNT_NAME containing LORI (from defs + contracts) ===")
cur.execute(
    """
    SELECT DISTINCT coa_account_name FROM account_contract_def
    WHERE UPPER(coa_account_name) LIKE '%LORI%'
    UNION
    SELECT DISTINCT coa_account_name FROM account_contract
    WHERE UPPER(coa_account_name) LIKE '%LORI%'
    ORDER BY 1
    """
)
print([r[0] for r in cur.fetchall()])

conn.close()
