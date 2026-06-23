import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

CONSTRAINT = """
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

# Find check_error column name
cur.execute(
    """
    SELECT column_name FROM user_tab_columns
    WHERE table_name = 'SECURITY' AND UPPER(column_name) LIKE '%CHECK%ERROR%'
    ORDER BY column_name
    """
)
print("Check error columns:", [r[0] for r in cur.fetchall()])

cur.execute("SELECT pack_product.is_a_product_installed('V') FROM dual")
print("Product V:", cur.fetchone()[0])

cur.execute("SELECT COUNT(*) FROM SECURITY WHERE CHECK_ERROR_NUMBER IS NOT NULL")
print("Rows with CHECK_ERROR_NUMBER:", cur.fetchone()[0])

cur.execute(
    """
    SELECT SECURITY_FAMILY, ACCRUAL_BASIS, INSTRUMENT_TYPE, COUNT(*)
    FROM SECURITY WHERE CHECK_ERROR_NUMBER IS NOT NULL
    GROUP BY SECURITY_FAMILY, ACCRUAL_BASIS, INSTRUMENT_TYPE
    ORDER BY COUNT(*) DESC
    """
)
print("\nBy family/accrual/instrument:")
for r in cur.fetchall():
    print(r)

cur.execute(
    f"""
    SELECT COUNT(*) FROM SECURITY
    WHERE CHECK_ERROR_NUMBER IS NOT NULL AND NOT ({CONSTRAINT})
    """
)
print(f"\nCHK_092 violations among error rows: {cur.fetchone()[0]}")

cur.execute(
    f"""
    SELECT COUNT(*) FROM SECURITY
    WHERE CHECK_ERROR_NUMBER IS NOT NULL AND ({CONSTRAINT})
    """
)
print(f"Already satisfy CHK_092: {cur.fetchone()[0]}")

cur.execute(
    """
    SELECT CHECK_ERROR_NUMBER, COUNT(*)
    FROM SECURITY WHERE CHECK_ERROR_NUMBER IS NOT NULL
    GROUP BY CHECK_ERROR_NUMBER ORDER BY COUNT(*) DESC FETCH FIRST 15 ROWS ONLY
    """
)
print("\nError numbers:")
for r in cur.fetchall():
    print(r)

cur.execute(
    """
    SELECT SECURITY_REFERENCE, SECURITY_FAMILY, ACCRUAL_BASIS, INSTRUMENT_TYPE, CHECK_ERROR_NUMBER
    FROM SECURITY WHERE CHECK_ERROR_NUMBER IS NOT NULL AND ROWNUM <= 8
    """
)
print("\nSamples:")
for r in cur.fetchall():
    print(r)

conn.close()
