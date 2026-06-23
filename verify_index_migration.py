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

queries = [
    ("security families", "SELECT security_family, COUNT(*) FROM security WHERE partition_key=:pk GROUP BY security_family ORDER BY 1"),
    ("options underlying", "SELECT underlying_family, COUNT(*) FROM options WHERE partition_key=:pk GROUP BY underlying_family"),
    ("future underlying", "SELECT underlying_family, COUNT(*) FROM future WHERE partition_key=:pk GROUP BY underlying_family"),
    ("idx refs now E", "SELECT COUNT(*) FROM security WHERE partition_key=:pk AND security_reference LIKE 'CDC_IDX%' AND security_family='E'"),
    ("options nominal stats", "SELECT MIN(nominal_position), MAX(nominal_position), ROUND(AVG(nominal_position),2) FROM options WHERE partition_key=:pk"),
    ("options errors", "SELECT COUNT(*) FROM options WHERE check_error_number IS NOT NULL"),
    ("future errors", "SELECT COUNT(*) FROM future WHERE check_error_number IS NOT NULL"),
    ("security errors", "SELECT COUNT(*) FROM security WHERE check_error_number IS NOT NULL"),
    (
        "orphan underlyings",
        """
        SELECT COUNT(*) FROM options o
        WHERE o.partition_key=:pk AND o.underlying_family='E'
          AND NOT EXISTS (
            SELECT 1 FROM security s
            WHERE s.partition_key=o.partition_key
              AND s.security_reference=o.underlying_security
              AND s.security_family='E'
          )
        """,
    ),
]
for label, sql in queries:
    cur.execute(sql, {"pk": pk})
    print(label, cur.fetchall())

conn.close()
