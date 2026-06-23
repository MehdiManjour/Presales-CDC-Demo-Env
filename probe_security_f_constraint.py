import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute("SELECT pack_product.is_a_product_installed('V') FROM dual")
v_installed = cur.fetchone()[0]
print("Product V installed:", v_installed)

cur.execute(
    """
    SELECT ACCRUAL_BASIS, INSTRUMENT_TYPE, COUNT(*)
    FROM SECURITY WHERE SECURITY_FAMILY = 'F'
    GROUP BY ACCRUAL_BASIS, INSTRUMENT_TYPE
    ORDER BY COUNT(*) DESC
    """
)
print("\nFund ACCRUAL_BASIS / INSTRUMENT_TYPE distribution:")
for r in cur.fetchall():
    print(r)

CONSTRAINT_EXPR = """
(
  (pack_product.is_a_product_installed('V') = 'Y'
    AND (
      (security_family IN ('B','C','T') AND accrual_basis IS NOT NULL)
      OR NVL(instrument_type, 'VANILLA') IN ('FIX_TO_FLT', 'STEP_UP')
      OR (security_family NOT IN ('B','C','T') AND accrual_basis IS NULL)
    )
  )
  OR
  (pack_product.is_a_product_installed('V') != 'Y'
    AND (
      (security_family IN ('B','C') AND accrual_basis IS NOT NULL)
      OR NVL(instrument_type, 'VANILLA') IN ('FIX_TO_FLT', 'STEP_UP')
      OR (security_family NOT IN ('B','C') AND accrual_basis IS NULL)
    )
  )
)
"""

cur.execute(
    f"""
    SELECT COUNT(*) FROM SECURITY
    WHERE SECURITY_FAMILY = 'F' AND NOT ({CONSTRAINT_EXPR})
    """
)
print(f"\nViolations before fix: {cur.fetchone()[0]}")

cur.execute(
    """
    SELECT SECURITY_REFERENCE, ACCRUAL_BASIS, INSTRUMENT_TYPE, SECURITY_TYPE
    FROM SECURITY WHERE SECURITY_FAMILY = 'F' AND ROWNUM <= 5
    """
)
print("\nSamples:")
for r in cur.fetchall():
    print(r)

conn.close()
