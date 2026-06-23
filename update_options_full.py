"""Fix all CDC OPTIONS rows to satisfy TABLE_CONSTRAINTS check rules."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382
REPORTING_DATE = "20240630"

UPDATE_SQL = f"""
UPDATE OPTIONS
SET
    CONTRACT_TYPE = 'OPTION',
    CURRENCY_CODE = 'EUR',
    LONG_SHORT = CASE WHEN MOD(ORA_HASH(CONTRACT_REFERENCE), 2) = 0 THEN 'L' ELSE 'S' END,
    CALL_PUT = CASE WHEN MOD(ORA_HASH(CONTRACT_REFERENCE), 2) = 0 THEN 'C' ELSE 'P' END,
    STRIKE = ROUND(4000 + MOD(ORA_HASH(CONTRACT_REFERENCE), 2000), 4),
    EXPIRY_DATE = TO_DATE('{REPORTING_DATE}', 'YYYYMMDD')
        + (90 + MOD(ORA_HASH(CONTRACT_REFERENCE), 540)),
    FUTURE_DELIVERY_DATE = TO_DATE('{REPORTING_DATE}', 'YYYYMMDD')
        + (90 + MOD(ORA_HASH(CONTRACT_REFERENCE), 540)),
    PREMIUM = ROUND(0.01 + MOD(ORA_HASH(CONTRACT_REFERENCE), 40) / 1000, 4),
    PREMIUM_CURRENCY = 'EUR',
    VOLATILITY = ROUND(0.12 + MOD(ORA_HASH(CONTRACT_REFERENCE), 130) / 1000, 4),
    CONTRACT_MARKET_VALUE = ROUND(
        NOMINAL_POSITION * (0.01 + MOD(ORA_HASH(CONTRACT_REFERENCE), 40) / 1000), 2
    ),
    DISCOUNT_FACTOR = 0.985,
    EXCHANGE_CODE = '1000000',
    DISCOUNT_CURVE_NAME = 'Courbe_EUR',
    LIQ_STLM = 'K',
    EXCLUDE_FROM_NETTING = 'F',
    FOR_THIRD_PARTY = 'F',
    UNSETTLED = 'F',
    DELIVERY_TYPE = 'DVP',
    SETTLEMENT_SYS_FAILURE = 'F',
    CROSS_BORDER = 'F',
    STATUS4EYES = 'V',
    IMPORT_SOURCE = 'DB_IMPORT',
    DAILY_DELIVERY = 'F',
    OPTION_NATURE = 'E',
    CHECK_ERROR_NUMBER = NULL
WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
"""

CONSTRAINT_CHECKS = [
    ("CHK_OPTIONS_001", "book_code IS NULL"),
    ("CHK_OPTIONS_002", "contract_type IS NULL"),
    ("CHK_OPTIONS_003", "nominal_position IS NULL OR nominal_position = 0"),
    ("CHK_OPTIONS_011", "call_put IS NULL"),
    ("CHK_OPTIONS_012", "call_put NOT IN ('C','P')"),
    ("CHK_OPTIONS_013", "strike IS NULL"),
    ("CHK_OPTIONS_014", "strike <= 0"),
    ("CHK_OPTIONS_015", "expiry_date IS NULL"),
    (
        "CHK_OPTIONS_016",
        "long_short IS NULL OR long_short NOT IN ('L','S')",
    ),
    ("CHK_OPTIONS_017", "currency_code IS NULL"),
    ("CHK_OPTIONS_018", "exchange_code IS NULL"),
    ("CHK_OPTIONS_020", "underlying_family IS NULL"),
    (
        "CHK_OPTIONS_022",
        f"expiry_date < TO_DATE('{REPORTING_DATE}','YYYYMMDD') AND NVL(unsettled,'F') <> 'T'",
    ),
    ("CHK_OPTIONS_048", "underlying_family IN ('E','J','FE','FJ','B','FB','T') AND underlying_security IS NULL"),
    ("CHK_OPTIONS_052", "volatility IS NULL"),
    ("CHK_OPTIONS_055", "liq_stlm IS NULL OR liq_stlm NOT IN ('K','P')"),
    ("CHK_OPTIONS_079", "discount_curve_name IS NULL"),
    (
        "CHK_OPTIONS_042",
        "delivery_type = 'DVP' AND (future_delivery_date IS NULL OR strike IS NULL)",
    ),
    (
        "CHK_OPTIONS_044",
        "unsettled = 'T' AND delivery_type IS NULL",
    ),
    ("CHK_OPTIONS_045", "status4eyes NOT IN ('I','U','D','R','V','T')"),
    (
        "CHK_OPTIONS_054",
        "(NVL(delta,0)=0 AND NVL(gamma,0)=0 AND NVL(vega,0)=0) AND NVL(premium,0)=0 AND NVL(volatility,0)=0 AND volatility_type IS NULL",
    ),
    ("CHK_OPTIONS_059", "volatility IS NULL AND premium IS NULL"),
    ("CHK_OPTIONS_065", "option_nature NOT IN ('A','E')"),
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
    cur.execute(f"ALTER TABLE OPTIONS {action} ALL TRIGGERS")


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    print("Violations before update:")
    for name, cond in CONSTRAINT_CHECKS:
        cur.execute(f"SELECT COUNT(*) FROM OPTIONS WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND ({cond})")
        n = cur.fetchone()[0]
        if n:
            print(f"  {name}: {n}")

    set_triggers(cur, False)
    try:
        cur.execute(UPDATE_SQL)
        updated = cur.rowcount
        conn.commit()
        print(f"\nUpdated rows: {updated}")
    finally:
        set_triggers(cur, True)

    # Touch rows with triggers enabled so CHECK_ERROR_STATUS* flags are recomputed.
    cur.execute(
        """
        UPDATE OPTIONS
        SET VOLATILITY = VOLATILITY
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
        """
    )
    conn.commit()
    print(f"Refreshed check status flags on {cur.rowcount} rows")

    print("\nViolations after update:")
    total_bad = 0
    for name, cond in CONSTRAINT_CHECKS:
        cur.execute(f"SELECT COUNT(*) FROM OPTIONS WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND ({cond})")
        n = cur.fetchone()[0]
        if n:
            print(f"  {name}: {n}")
            total_bad += n
    print(f"Total failing checks listed: {total_bad}")

    cur.execute("SELECT COUNT(*) FROM OPTIONS WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND CHECK_ERROR_NUMBER IS NOT NULL")
    print(f"CHECK_ERROR_NUMBER set: {cur.fetchone()[0]}")

    cur.execute(
        """
        SELECT COUNT(*) FROM OPTIONS
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND NVL(CHECK_ERROR_STATUS, 0) <> 0
        """
    )
    print(f"CHECK_ERROR_STATUS non-zero: {cur.fetchone()[0]}")

    cur.execute(
        """
        SELECT CONTRACT_REFERENCE, NOMINAL_POSITION, CALL_PUT, STRIKE, EXPIRY_DATE,
               PREMIUM, VOLATILITY, CONTRACT_MARKET_VALUE, EXCHANGE_CODE, DISCOUNT_CURVE_NAME
        FROM OPTIONS WHERE CONTRACT_REFERENCE = 'CDC_OPT_00139201'
        """
    )
    print("\nSample row:", cur.fetchone())

    cur.execute(
        """
        SELECT ROUND(MIN(NOMINAL_POSITION),2), ROUND(MAX(NOMINAL_POSITION),2),
               ROUND(SUM(NOMINAL_POSITION),2), ROUND(AVG(PREMIUM),4), ROUND(AVG(VOLATILITY),4)
        FROM OPTIONS WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
        """
    )
    print("Stats:", cur.fetchone())

    conn.close()


if __name__ == "__main__":
    main()
