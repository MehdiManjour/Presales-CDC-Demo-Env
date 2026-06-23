"""Fix all CDC FOREX rows for TABLE_CONSTRAINTS compliance."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382
REPORTING_DATE = "20240630"

UPDATE_SQL = f"""
UPDATE FOREX
SET
    BOOK_CODE = NVL(BOOK_CODE, 'MM_DB1'),
    CONTRACT_TYPE = NVL(CONTRACT_TYPE, 'DERIFXFORWRD'),
    DELETED = NVL(DELETED, 'F'),
    EXCLUDE_FROM_NETTING = NVL(EXCLUDE_FROM_NETTING, 'F'),
    FOR_THIRD_PARTY = NVL(FOR_THIRD_PARTY, 'F'),
    DELIVERY_TYPE = NVL(DELIVERY_TYPE, 'DVP'),
    SETTLEMENT_SYS_FAILURE = NVL(SETTLEMENT_SYS_FAILURE, 'F'),
    CROSS_BORDER = NVL(CROSS_BORDER, 'F'),
    STATUS4EYES = 'V',
    FX_RISK_EXEMPTION = NVL(FX_RISK_EXEMPTION, 'F'),
    FLAG_ADJUSTMENT = NVL(FLAG_ADJUSTMENT, 'N'),
    IMPORT_SOURCE = 'DB_IMPORT',
    PURCHASE_DISCOUNT_CURVE_NAME = NVL(PURCHASE_DISCOUNT_CURVE_NAME, 'Courbe_EUR'),
    SALE_DISCOUNT_CURVE_NAME = CASE SALE_CCY
        WHEN 'USD' THEN 'Courbe_USD'
        WHEN 'GBP' THEN 'Courbe_GBP'
        WHEN 'CHF' THEN 'Courbe_CHF'
        WHEN 'JPY' THEN 'Courbe_JPY'
        ELSE NVL(SALE_DISCOUNT_CURVE_NAME, 'Courbe_' || SALE_CCY)
    END,
    TRADE_DATE = NVL(
        TRADE_DATE,
        TO_DATE('{REPORTING_DATE}', 'YYYYMMDD') - (30 + MOD(ORA_HASH(CONTRACT_REFERENCE), 60))
    ),
    VALUE_DATE = NVL(
        VALUE_DATE,
        CASE
            WHEN IS_SPOT = 'Y' THEN TO_DATE('{REPORTING_DATE}', 'YYYYMMDD')
            ELSE TO_DATE('{REPORTING_DATE}', 'YYYYMMDD') + (16 + MOD(ORA_HASH(CONTRACT_REFERENCE), 180))
        END
    ),
    UNSETTLED = CASE
        WHEN IS_SPOT = 'Y'
             AND NVL(VALUE_DATE, TO_DATE('{REPORTING_DATE}', 'YYYYMMDD'))
                 <= TO_DATE('{REPORTING_DATE}', 'YYYYMMDD')
            THEN 'T'
        ELSE NVL(UNSETTLED, 'F')
    END,
    DELIVERY_DATE = CASE
        WHEN NVL(DELIVERY_TYPE, 'DVP') = 'DVP' THEN GREATEST(
            NVL(
                TRADE_DATE,
                TO_DATE('{REPORTING_DATE}', 'YYYYMMDD') - (30 + MOD(ORA_HASH(CONTRACT_REFERENCE), 60))
            ),
            NVL(
                VALUE_DATE,
                CASE
                    WHEN IS_SPOT = 'Y' THEN TO_DATE('{REPORTING_DATE}', 'YYYYMMDD')
                    ELSE TO_DATE('{REPORTING_DATE}', 'YYYYMMDD') + (16 + MOD(ORA_HASH(CONTRACT_REFERENCE), 180))
                END
            )
        )
        ELSE DELIVERY_DATE
    END,
    MATURITY_DATE = NULL,
    PURCHASE_CCY_NOMINAL_FAR_LEG = NULL,
    SALE_CCY_NOMINAL_FAR_LEG = NULL,
    REMARGINING_FREQUENCY = CASE
        WHEN REMARGINING_FREQUENCY IS NOT NULL AND REMARGINING_FREQUENCY <= 0 THEN NULL
        ELSE REMARGINING_FREQUENCY
    END,
    MATURITY_EFF = CASE
        WHEN MATURITY_EFF IS NOT NULL AND MATURITY_EFF <= 0 THEN NULL
        ELSE MATURITY_EFF
    END,
    LGD_RATING = CASE
        WHEN LGD_RATING IS NOT NULL AND LGD_RATING_AGENCY IS NULL THEN NULL
        ELSE LGD_RATING
    END,
    CHECK_ERROR_NUMBER = NULL
WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
"""

CONSTRAINT_CHECKS = [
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
    ("CHK_FOREX_019", "mark_to_model_amount IS NOT NULL AND mark_to_model_ccy IS NULL"),
    ("CHK_FOREX_021", "for_third_party IS NULL OR for_third_party NOT IN ('T','F')"),
    ("CHK_FOREX_025", "unsettled IS NULL OR unsettled NOT IN ('T','F')"),
    ("CHK_FOREX_026", "delivery_type IS NULL OR delivery_type NOT IN ('DVP','FDE')"),
    ("CHK_FOREX_027", "settlement_sys_failure IS NULL OR settlement_sys_failure NOT IN ('T','F')"),
    ("CHK_FOREX_028", "cross_border IS NULL OR cross_border NOT IN ('T','F')"),
    ("CHK_FOREX_029", "delivery_date IS NOT NULL AND (trade_date IS NULL OR trade_date > delivery_date)"),
    ("CHK_FOREX_030", "delivery_type = 'DVP' AND delivery_date IS NULL"),
    ("CHK_FOREX_031", "delivery_type = 'FDE' AND (pay_date IS NULL OR receive_date IS NULL)"),
    ("CHK_FOREX_032", "unsettled = 'T' AND delivery_type IS NULL"),
    ("CHK_FOREX_033", "status4eyes IS NULL OR status4eyes NOT IN ('I','U','D','R','V','T')"),
    ("CHK_FOREX_034", "purchase_ccy_nominal IS NULL OR purchase_ccy_nominal < 0"),
    ("CHK_FOREX_035", "sale_ccy_nominal IS NULL OR sale_ccy_nominal < 0"),
    ("CHK_FOREX_037", "lgd_rating IS NOT NULL AND lgd_rating_agency IS NULL"),
    ("CHK_FOREX_038", "purchase_discount_curve_name IS NULL OR sale_discount_curve_name IS NULL"),
    ("CHK_FOREX_040", "fx_risk_exemption IS NULL OR fx_risk_exemption NOT IN ('T','F')"),
    ("CHK_FOREX_041", "flag_adjustment IS NOT NULL AND flag_adjustment NOT IN ('D','R','T','N','r')"),
    ("CHK_FOREX_056", "is_spot = 'S' AND maturity_date IS NULL"),
    ("CHK_FOREX_057", "is_spot = 'S' AND (maturity_date IS NULL OR maturity_date <= value_date)"),
    ("CHK_FOREX_058", "is_spot = 'S' AND purchase_ccy_nominal_far_leg IS NULL"),
    ("CHK_FOREX_059", "is_spot = 'S' AND (purchase_ccy_nominal_far_leg IS NULL OR purchase_ccy_nominal_far_leg <= 0)"),
    ("CHK_FOREX_060", "is_spot = 'S' AND sale_ccy_nominal_far_leg IS NULL"),
    ("CHK_FOREX_061", "is_spot = 'S' AND (sale_ccy_nominal_far_leg IS NULL OR sale_ccy_nominal_far_leg <= 0)"),
    ("CHK_FOREX_062", "is_spot <> 'S' AND maturity_date IS NOT NULL"),
    ("CHK_FOREX_063", "is_spot <> 'S' AND purchase_ccy_nominal_far_leg IS NOT NULL"),
    ("CHK_FOREX_064", "is_spot <> 'S' AND sale_ccy_nominal_far_leg IS NOT NULL"),
    ("CHK_FOREX_065", "is_spot <> 'Y' AND trade_date IS NOT NULL AND trade_date > value_date"),
    ("CHK_FOREX_069", "contract_fx_rate IS NOT NULL AND contract_fx_rate <= 0"),
    ("CHK_FOREX_070", "is_spot = 'D' AND (est_spot_fx_rate IS NULL OR est_spot_fx_rate <= 0)"),
    ("CHK_FOREX_071", "is_spot = 'D' AND (est_settlement_fx_rate IS NULL OR est_settlement_fx_rate <= 0)"),
    ("CHK_FOREX_074", "import_cf IS NOT NULL AND import_cf <> 'A'"),
    ("CHK_FOREX_075", "retained_vm = 'T' AND clearing_house_code IS NULL"),
    ("CHK_FOREX_076", "retained_vm IS NOT NULL AND retained_vm NOT IN ('T','F')"),
    ("CHK_FOREX_077", "resettable_mtm IS NOT NULL AND resettable_mtm NOT IN ('T','F')"),
    ("CHK_FOREX_078", "swwr IS NOT NULL AND swwr NOT IN ('T','F')"),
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


def set_triggers(cur, enable: bool) -> None:
    action = "ENABLE" if enable else "DISABLE"
    cur.execute(f"ALTER TABLE FOREX {action} ALL TRIGGERS")


def count_violations(cur) -> list[tuple[str, int]]:
    out = []
    for name, cond in CONSTRAINT_CHECKS:
        cur.execute(
            f"SELECT COUNT(*) FROM FOREX WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND ({cond})"
        )
        n = cur.fetchone()[0]
        if n:
            out.append((name, n))
    return out


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    cur.execute(
        "SELECT COUNT(*) FROM FOREX WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND CHECK_ERROR_NUMBER IS NOT NULL"
    )
    print(f"CHECK_ERROR_NUMBER before: {cur.fetchone()[0]}")

    print("\nViolations before:")
    for name, n in count_violations(cur):
        print(f"  {name}: {n}")

    set_triggers(cur, False)
    try:
        cur.execute(UPDATE_SQL)
        updated = cur.rowcount
        conn.commit()
        print(f"\nUpdated rows: {updated}")
    finally:
        set_triggers(cur, True)

    cur.execute(
        """
        UPDATE FOREX
        SET PURCHASE_CCY_NOMINAL = PURCHASE_CCY_NOMINAL
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
        """
    )
    conn.commit()
    print(f"Refreshed check status on {cur.rowcount} rows")

    print("\nViolations after:")
    after = count_violations(cur)
    if not after:
        print("  (none)")
    for name, n in after:
        print(f"  {name}: {n}")

    cur.execute(
        "SELECT COUNT(*) FROM FOREX WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND CHECK_ERROR_NUMBER IS NOT NULL"
    )
    print(f"\nCHECK_ERROR_NUMBER after: {cur.fetchone()[0]}")

    cur.execute(
        """
        SELECT CHECK_ERROR_NUMBER, COUNT(*)
        FROM FOREX
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND CHECK_ERROR_NUMBER IS NOT NULL
        GROUP BY CHECK_ERROR_NUMBER
        """
    )
    for row in cur.fetchall():
        print(f"  remaining error {row[0]}: {row[1]} rows")

    cur.execute(
        """
        SELECT CONTRACT_REFERENCE, IS_SPOT, TRADE_DATE, VALUE_DATE, DELIVERY_DATE,
               DELIVERY_TYPE, UNSETTLED, CHECK_ERROR_NUMBER
        FROM FOREX
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND ROWNUM <= 3
        ORDER BY CONTRACT_REFERENCE
        """
    )
    print("\nSamples:")
    for row in cur.fetchall():
        print(row)

    conn.close()


if __name__ == "__main__":
    main()
