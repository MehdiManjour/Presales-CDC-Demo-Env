"""Check constraints before/after index migration."""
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

for table in ["SECURITY", "OPTIONS", "FUTURE"]:
    cur.execute(
        f"""
        SELECT COUNT(*) FROM {table}
        WHERE security_family = 'I' OR underlying_family = 'J'
        """ if table == "SECURITY" else f"""
        SELECT COUNT(*) FROM {table} WHERE underlying_family = 'J'
        """
    )
    print(f"{table} to migrate:", cur.fetchone()[0])

    cur.execute(f"SELECT COUNT(*) FROM {table} WHERE check_error_number IS NOT NULL")
    print(f"  check errors before:", cur.fetchone()[0])

cur.execute("SELECT COUNT(*) FROM security WHERE security_family='I'")
print("index securities:", cur.fetchone()[0])

# Validate national_market FR vs 401
cur.execute("SELECT code FROM national_market WHERE code IN ('FR','401')")
print("national_market codes:", cur.fetchall())

conn.close()
