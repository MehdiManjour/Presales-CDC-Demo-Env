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

print("=== ACCOUNT_CONTRACT table_name distribution ===")
cur.execute(
    """
    SELECT table_name, COUNT(*)
    FROM account_contract
    GROUP BY table_name
    ORDER BY COUNT(*) DESC
    """
)
for r in cur.fetchall():
    print(r)

print("\n=== SECURITY mappings by family ===")
cur.execute(
    """
    SELECT s.security_family, ac.coa_account_name, COUNT(*)
    FROM account_contract ac
    JOIN security s ON s.security_reference = ac.contract_ref
    WHERE ac.table_name = 'SECURITY'
    GROUP BY s.security_family, ac.coa_account_name
    ORDER BY s.security_family, COUNT(*) DESC
    """
)
for r in cur.fetchall():
    print(r)

print("\n=== ACCOUNT_CONTRACT_DEF for SECURITY table ===")
cur.execute(
    """
    SELECT coa_account_name, sql_expression
    FROM account_contract_def
    WHERE UPPER(sql_expression) LIKE '%SECURITY.%'
       OR UPPER(sql_expression) LIKE '%SECURITY_FAMILY%'
    ORDER BY coa_account_name
    """
)
for r in cur.fetchall()[:40]:
    print(r)

cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
pk = "S00000000142"
print("\n=== CDC index securities sample ===")
cur.execute(
    """
    SELECT security_reference, security_family, security_desc, is_index
    FROM security
    WHERE partition_key = :pk AND security_family = 'I'
    FETCH FIRST 5 ROWS ONLY
    """,
    {"pk": pk},
)
for r in cur.fetchall():
    print(r)

cur.execute(
    "SELECT COUNT(*) FROM security WHERE partition_key=:pk AND security_family='I'",
    {"pk": pk},
)
print("index securities total:", cur.fetchone()[0])

conn.close()
