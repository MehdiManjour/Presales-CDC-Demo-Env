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

# Broader COA search
for pat in ["%INDIC%", "%IND%", "%FUTUR%", "%OPT%", "%ACTION%", "%TITRE%"]:
    cur.execute(
        """
        SELECT coa_node_name, coa_parent_node_name
        FROM coa_node
        WHERE UPPER(coa_node_name) LIKE :p
        ORDER BY 1
        """,
        {"p": pat.upper()},
    )
    rows = cur.fetchall()
    if rows:
        print(f"\nCOA_NODE {pat}:")
        for r in rows:
            print(" ", r)

# ACCOUNT_CONTRACT_DEF for underlying family J or index securities
cur.execute(
    """
    SELECT coa_account_name, run_order, sql_expression
    FROM account_contract_def
    WHERE UPPER(sql_expression) LIKE '%UNDERLYING%'
       OR UPPER(sql_expression) LIKE '%FAMILY%'
       OR UPPER(sql_expression) LIKE '%''J''%'
    ORDER BY run_order, coa_account_name
    """
)
print("\n=== DEFS with UNDERLYING/FAMILY/J ===")
for r in cur.fetchall():
    print(r)

cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
pk = "S00000000142"

print("\n=== CDC index securities ===")
cur.execute(
    """
    SELECT security_family, COUNT(*)
    FROM security
    WHERE partition_key = :pk AND security_reference LIKE 'CDC_IDX%'
    GROUP BY security_family
    """,
    {"pk": pk},
)
print("securities:", cur.fetchall())

cur.execute(
    """
    SELECT COUNT(*)
    FROM security_positions sp
    JOIN security s ON s.security_reference = sp.security_reference
                   AND s.partition_key = sp.partition_key
    WHERE sp.partition_key = :pk AND s.security_family = 'I'
    """,
    {"pk": pk},
)
print("security_positions on index:", cur.fetchone()[0])

cur.execute(
    """
    SELECT underlying_family, COUNT(*) FROM options
    WHERE partition_key = :pk AND contract_reference LIKE 'CDC_%'
    GROUP BY underlying_family
    """,
    {"pk": pk},
)
print("options underlying_family:", cur.fetchall())

cur.execute(
    """
    SELECT underlying_family, COUNT(*) FROM future
    WHERE partition_key = :pk AND contract_reference LIKE 'CDC_%'
    GROUP BY underlying_family
    """,
    {"pk": pk},
)
print("future underlying_family:", cur.fetchall())

# GL mapping for index in reference
cur.execute(
    """
    SELECT table_name, column_name FROM user_tab_columns
    WHERE table_name = 'GL_REC_MAPPING' ORDER BY column_id
    """
)
print("\nGL_REC_MAPPING cols:", [r[0] for r in cur.fetchall()][:15])

conn.close()
