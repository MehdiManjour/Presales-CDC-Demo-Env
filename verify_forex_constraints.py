"""Check FOREX constraint violations for CDC rows."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382
REPORTING_DATE = "20240630"

CHECKS = [
    ("CHK_FOREX_001", "book_code IS NULL"),
    ("CHK_FOREX_002", "contract_type IS NULL"),
    ("CHK_FOREX_003", "purchase_ccy IS NULL"),
    ("CHK_FOREX_004", "is_spot='D' AND purchase_ccy_nominal IS NULL"),
    ("CHK_FOREX_005", "sale_ccy IS NULL"),
    ("CHK_FOREX_006", "is_spot='D' AND sale_ccy_nominal IS NULL"),
    ("CHK_FOREX_007", "purchase_ccy_nominal IS NULL OR purchase_ccy_nominal <= 0"),
    ("CHK_FOREX_008", "sale_ccy_nominal IS NULL OR sale_ccy_nominal <= 0"),
    ("CHK_FOREX_009", "deleted IS NULL OR deleted NOT IN ('T','F')"),
    ("CHK_FOREX_010", "counterparty_code IS NULL"),
    (
        "CHK_FOREX_011",
        f"is_spot <> 'S' AND value_date <= TO_DATE('{REPORTING_DATE}','YYYYMMDD') "
        f"AND NVL(unsettled,'F') <> 'T'",
    ),
    (
        "CHK_FOREX_012",
        "replacement_cost IS NOT NULL AND replacement_cost <> 0 AND replacement_cost_ccy IS NULL",
    ),
    ("CHK_FOREX_013", "is_spot IS NULL OR is_spot NOT IN ('Y','N','S','D')"),
    ("CHK_FOREX_014", "is_spot <> 'Y' AND value_date IS NULL"),
    ("CHK_FOREX_015", "exclude_from_netting IS NULL OR exclude_from_netting NOT IN ('T','F')"),
    ("CHK_FOREX_016", "remargining_frequency IS NOT NULL AND remargining_frequency <= 0"),
    ("CHK_FOREX_017", "maturity_eff IS NOT NULL AND maturity_eff <= 0"),
    (
        "CHK_FOREX_019",
        "mark_to_model_amount IS NOT NULL AND mark_to_model_ccy IS NULL",
    ),
    ("CHK_FOREX_021", "for_third_party IS NULL OR for_third_party NOT IN ('T','F')"),
    ("CHK_FOREX_025", "unsettled IS NULL OR unsettled NOT IN ('T','F')"),
    ("CHK_FOREX_026", "delivery_type IS NULL OR delivery_type NOT IN ('DVP','FDE')"),
    ("CHK_FOREX_027", "settlement_sys_failure IS NULL OR settlement_sys_failure NOT IN ('T','F')"),
    ("CHK_FOREX_028", "cross_border IS NULL OR cross_border NOT IN ('T','F')"),
    (
        "CHK_FOREX_029",
        "delivery_date IS NOT NULL AND (trade_date IS NULL OR trade_date > delivery_date)",
    ),
    ("CHK_FOREX_030", "delivery_type = 'DVP' AND delivery_date IS NULL"),
    (
        "CHK_FOREX_031",
        "delivery_type = 'FDE' AND (pay_date IS NULL OR receive_date IS NULL)",
    ),
    ("CHK_FOREX_032", "unsettled = 'T' AND delivery_type IS NULL"),
    ("CHK_FOREX_033", "status4eyes IS NULL OR status4eyes NOT IN ('I','U','D','R','V','T')"),
    ("CHK_FOREX_034", "purchase_ccy_nominal IS NULL OR purchase_ccy_nominal < 0"),
    ("CHK_FOREX_035", "sale_ccy_nominal IS NULL OR sale_ccy_nominal < 0"),
    ("CHK_FOREX_037", "lgd_rating IS NOT NULL AND lgd_rating_agency IS NULL"),
    (
        "CHK_FOREX_038",
        "purchase_discount_curve_name IS NULL OR sale_discount_curve_name IS NULL",
    ),
    ("CHK_FOREX_040", "fx_risk_exemption IS NULL OR fx_risk_exemption NOT IN ('T','F')"),
    (
        "CHK_FOREX_041",
        "flag_adjustment IS NOT NULL AND flag_adjustment NOT IN ('D','R','T','N','r')",
    ),
    ("CHK_FOREX_065", "is_spot <> 'Y' AND trade_date IS NOT NULL AND trade_date > value_date"),
    ("CHK_FOREX_062", "is_spot <> 'S' AND maturity_date IS NOT NULL"),
    ("CHK_FOREX_063", "is_spot <> 'S' AND purchase_ccy_nominal_far_leg IS NOT NULL"),
    ("CHK_FOREX_064", "is_spot <> 'S' AND sale_ccy_nominal_far_leg IS NOT NULL"),
]


def connect():
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    o = cfg["oracle"]
    return oracledb.connect(
        user=o["username"],
        password=o["password"],
        host=o["host"],
        port=o["port"],
        service_name=o["service_name"],
    )


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])
    print("FOREX constraint violations:")
    for name, cond in CHECKS:
        cur.execute(
            f"SELECT COUNT(*) FROM FOREX WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND ({cond})"
        )
        n = cur.fetchone()[0]
        if n:
            print(f"  {name}: {n}")
    conn.close()


if __name__ == "__main__":
    main()
