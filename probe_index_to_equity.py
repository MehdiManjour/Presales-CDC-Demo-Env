"""Probe index vs equity security fields for I->E migration."""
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
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
pk = "S00000000142"

print("=== INDEX securities sample ===")
cur.execute(
    """
    SELECT security_reference, security_family, security_type, is_fund, is_index,
           currency_code, national_market, discount_curve_name, issuer_code,
           price_indicator, unity_nominal, issue_date, maturity_date
    FROM security
    WHERE partition_key = :pk AND security_family = 'I'
    FETCH FIRST 3 ROWS ONLY
    """,
    {"pk": pk},
)
cols = [d[0] for d in cur.description]
for r in cur.fetchall():
    print(dict(zip(cols, r)))

print("\n=== EQUITY securities sample ===")
cur.execute(
    """
    SELECT security_reference, security_family, security_type, is_fund, is_index,
           currency_code, national_market, discount_curve_name, issuer_code,
           price_indicator, unity_nominal, issue_date, maturity_date
    FROM security
    WHERE partition_key = :pk AND security_family = 'E'
    FETCH FIRST 3 ROWS ONLY
    """,
    {"pk": pk},
)
for r in cur.fetchall():
    print(dict(zip(cols, r)))

print("\n=== EQUITY security_type values ===")
cur.execute(
    """
    SELECT DISTINCT security_type FROM security
    WHERE partition_key = :pk AND security_family = 'E'
    """,
    {"pk": pk},
)
print(cur.fetchall())

print("\n=== INDEX security_type values ===")
cur.execute(
    """
    SELECT DISTINCT security_type FROM security
    WHERE partition_key = :pk AND security_family = 'I'
    """,
    {"pk": pk},
)
print(cur.fetchall())

print("\n=== CONTRACT_TYPES for EQUITY vs INDEX_LIST ===")
cur.execute(
    """
    SELECT ct_code_user, contract_category
    FROM contract_types
    WHERE contract_category IN ('EQUITY', 'INDEX_LIST')
    FETCH FIRST 20 ROWS ONLY
    """
)
for r in cur.fetchall():
    print(r)

print("\n=== OPTIONS/FUTURE underlying counts ===")
cur.execute(
    "SELECT underlying_family, COUNT(*) FROM options WHERE partition_key=:pk GROUP BY underlying_family",
    {"pk": pk},
)
print("options", cur.fetchall())
cur.execute(
    "SELECT underlying_family, COUNT(*) FROM future WHERE partition_key=:pk GROUP BY underlying_family",
    {"pk": pk},
)
print("future", cur.fetchall())

print("\n=== Index underlyings used in options (sample) ===")
cur.execute(
    """
    SELECT DISTINCT o.underlying_security, s.security_family
    FROM options o
    LEFT JOIN security s ON s.security_reference = o.underlying_security
                          AND s.partition_key = o.partition_key
    WHERE o.partition_key = :pk AND o.underlying_family = 'J'
    FETCH FIRST 5 ROWS ONLY
    """,
    {"pk": pk},
)
print(cur.fetchall())

conn.close()
