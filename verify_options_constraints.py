import json
import oracledb

cfg = json.load(open(r"C:\Tools\rfo-mcp-0.6\config.json"))
o = cfg["oracle"]
conn = oracledb.connect(user=o["username"], password=o["password"], host=o["host"], port=o["port"], service_name=o["service_name"])
cur = conn.cursor()
cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])

EXTRA = [
    ("CHK_OPTIONS_004-006", "NVL(notional_maturity_years,-1)<0 OR NVL(notional_maturity_months,-1)<0 OR NVL(notional_maturity_days,-1)<0"),
    ("CHK_OPTIONS_007-008", "NVL(notional_rate,0)<-50"),
    ("CHK_OPTIONS_019", "NVL(discount_factor,1)<=0"),
    ("CHK_OPTIONS_024", "exclude_from_netting NOT IN ('T','F')"),
    ("CHK_OPTIONS_033", "for_third_party NOT IN ('T','F')"),
    ("CHK_OPTIONS_037", "unsettled NOT IN ('T','F')"),
    ("CHK_OPTIONS_038", "delivery_type NOT IN ('DVP','FDE')"),
    ("CHK_OPTIONS_039", "settlement_sys_failure NOT IN ('T','F')"),
    ("CHK_OPTIONS_040", "cross_border NOT IN ('T','F')"),
    ("CHK_OPTIONS_056", "daily_delivery NOT IN ('T','F')"),
    ("CHK_OPTIONS_090", "NVL(retained_vm,'F') NOT IN ('T','F')"),
    ("CHK_OPTIONS_091", "NVL(resettable_mtm,'F') NOT IN ('T','F')"),
    ("CHK_OPTIONS_092", "NVL(swwr,'F') NOT IN ('T','F')"),
    ("CHK_OPTIONS_029", "future_delivery_date IS NOT NULL AND expiry_date IS NOT NULL AND future_delivery_date < expiry_date"),
    ("CHK_OPTIONS_030", "mark_to_model_amount IS NOT NULL AND mark_to_model_ccy IS NULL"),
    ("CHK_OPTIONS_053", "lgd_rating_agency IS NULL AND lgd_rating IS NOT NULL"),
    ("CHK_OPTIONS_081", "NVL(payoff_exchange_rate,-1)<0"),
]

for name, cond in EXTRA:
    cur.execute(f"SELECT COUNT(*) FROM OPTIONS WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND ({cond})")
    n = cur.fetchone()[0]
    if n:
        print(f"{name}: {n}")

print("done - no output means all pass")

try:
    cur.callproc("PACK_BATCH.RECHECK_TABLE", ["OPTIONS", "Y"])
    conn.commit()
    print("RECHECK_TABLE OK")
except oracledb.Error as e:
    print("RECHECK:", str(e)[:200])

cur.execute("SELECT COUNT(*) FROM OPTIONS WHERE CHECK_ERROR_NUMBER IS NOT NULL")
print("check errors after recheck:", cur.fetchone()[0])

conn.close()
