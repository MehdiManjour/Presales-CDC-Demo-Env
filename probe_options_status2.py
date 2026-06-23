import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

cur.execute(
    """
    SELECT CHECK_ERROR_STATUS, CHECK_ERROR_STATUS_A, CHECK_ERROR_STATUS_B,
           CHECK_ERROR_STATUS_L, CHECK_ERROR_STATUS_S, CHECK_ERROR_STATUS_V,
           CONTRACT_REFERENCE
    FROM OPTIONS WHERE CHECK_ERROR_STATUS <> 0 AND ROWNUM = 3
    """
)
for r in cur.fetchall():
    print(r)

# Map status bits to constraints - sample from table_constraints
cur.execute(
    """
    SELECT constraint_id, constraint_name, products
    FROM table_constraints
    WHERE table_name = 'OPTIONS' AND constraint_type = 'C'
    AND constraint_id IN (7862,7863,7864,7871,7873,7875,7876,7877,7878,7912,7915,7939)
    ORDER BY constraint_id
    """
)
print("\nconstraints:", cur.fetchall())

conn.close()
