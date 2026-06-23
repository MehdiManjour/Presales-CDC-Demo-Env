"""Fix all CDC FUTURE rows for TABLE_CONSTRAINTS compliance."""
from __future__ import annotations

import json
import random
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382
FUTURE_TARGET_EUR = 10_000_000_000.0
REPORTING_DATE = "20240630"
SEED = 42

UPDATE_SQL = f"""
UPDATE FUTURE
SET
    CONTRACT_TYPE = 'FUTURE',
    UNDERLYING_FAMILY = 'E',
    UNDERLYING_SECURITY = :underlying_security,
    CURRENCY_CODE = 'EUR',
    LONG_SHORT = CASE WHEN MOD(ORA_HASH(CONTRACT_REFERENCE), 2) = 0 THEN 'L' ELSE 'S' END,
    NOMINAL_POSITION = :nominal_position,
    TRADED_FUTURES_PRICE = ROUND(4000 + MOD(ORA_HASH(CONTRACT_REFERENCE), 2000), 4),
    QUOTED_FUTURES_PRICE = ROUND(4000 + MOD(ORA_HASH(CONTRACT_REFERENCE), 2000) + 2, 4),
    CONTRACT_MARKET_VALUE = ROUND(:nominal_position * 0.98, 2),
    FUTURE_DELIVERY_DATE = TO_DATE('{REPORTING_DATE}', 'YYYYMMDD')
        + (90 + MOD(ORA_HASH(CONTRACT_REFERENCE), 540)),
    EXCHANGE_CODE = '1000000',
    DISCOUNT_CURVE_NAME = 'Courbe_EUR',
    LIQ_STLM = 'K',
    DELIVERY_TYPE = 'DVP',
    AGREED_SETTLEMENT_VALUE = ROUND(:nominal_position * 0.98, 2),
    EXCLUDE_FROM_NETTING = 'F',
    FOR_THIRD_PARTY = 'F',
    UNSETTLED = 'F',
    SETTLEMENT_SYS_FAILURE = 'F',
    CROSS_BORDER = 'F',
    STATUS4EYES = 'V',
    IMPORT_SOURCE = 'DB_IMPORT',
    DAILY_DELIVERY = 'F',
    STOCK_FINANCING = 'F',
    RIGHT_TO_RECOUP_LOSS = 'F',
    FULL_RECOURSE = 'F',
    OPTION_TO_VARY_SELLING_PRICE = 'F',
    FLAG_ADJUSTMENT = 'N',
    CHECK_ERROR_NUMBER = NULL
WHERE CONTRACT_REFERENCE = :contract_reference
"""

CONSTRAINT_CHECKS = [
    ("CHK_FUTURE_003", "nominal_position IS NULL OR nominal_position = 0"),
    ("CHK_FUTURE_004", "future_delivery_date IS NULL"),
    ("CHK_FUTURE_011", "long_short IS NULL OR long_short NOT IN ('L','S')"),
    ("CHK_FUTURE_012", "currency_code IS NULL"),
    ("CHK_FUTURE_013", "exchange_code IS NULL"),
    ("CHK_FUTURE_014", "underlying_family IS NULL"),
    ("CHK_FUTURE_039", "underlying_family IN ('E','J','B','T') AND underlying_security IS NULL"),
    ("CHK_FUTURE_044", "traded_futures_price IS NULL OR traded_futures_price < 0"),
    ("CHK_FUTURE_049", "liq_stlm IS NULL OR liq_stlm NOT IN ('K','P')"),
    ("CHK_FUTURE_066", "underlying_family IN ('E','J','I') AND traded_futures_price IS NULL"),
    ("CHK_FUTURE_083", "discount_curve_name IS NULL AND NVL(underlying_family,'X') <> 'A'"),
    ("CHK_FUTURE_032", "trade_date > future_delivery_date"),
    ("CHK_FUTURE_072", f"TO_DATE('{REPORTING_DATE}','YYYYMMDD') >= future_delivery_date"),
    ("CHK_FUTURE_033", "delivery_type = 'DVP' AND (future_delivery_date IS NULL OR agreed_settlement_value IS NULL)"),
    ("CHK_FUTURE_037", "status4eyes NOT IN ('I','U','D','R','V','T')"),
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


def notionals_for_target(total: float, count: int, rng: random.Random) -> list[float]:
    if count == 0:
        return []
    base = total / count
    raw = [base * rng.uniform(0.6, 1.4) for _ in range(count)]
    scale = total / sum(raw)
    return [round(v * scale, 2) for v in raw]


def set_triggers(cur, enable: bool) -> None:
    action = "ENABLE" if enable else "DISABLE"
    cur.execute(f"ALTER TABLE FUTURE {action} ALL TRIGGERS")


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    cur.execute(
        """
        SELECT SECURITY_REFERENCE FROM SECURITY
        WHERE SECURITY_FAMILY = 'E' AND SECURITY_REFERENCE LIKE 'CDC_IDX%'
        ORDER BY SECURITY_REFERENCE
        """
    )
    index_refs = [r[0] for r in cur.fetchall()]
    if not index_refs:
        raise RuntimeError("No CDC index securities found for future underlyings")

    cur.execute(
        """
        SELECT CONTRACT_REFERENCE FROM FUTURE
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
        ORDER BY CONTRACT_REFERENCE
        """
    )
    contracts = [r[0] for r in cur.fetchall()]
    notionals = notionals_for_target(FUTURE_TARGET_EUR, len(contracts), random.Random(SEED))

    print("Violations before:")
    for name, cond in CONSTRAINT_CHECKS:
        cur.execute(f"SELECT COUNT(*) FROM FUTURE WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND ({cond})")
        n = cur.fetchone()[0]
        if n:
            print(f"  {name}: {n}")

    updates = []
    for i, (cref, nominal) in enumerate(zip(contracts, notionals)):
        updates.append(
            {
                "contract_reference": cref,
                "underlying_security": index_refs[i % len(index_refs)],
                "nominal_position": nominal,
            }
        )

    set_triggers(cur, False)
    try:
        cur.executemany(UPDATE_SQL, updates)
        conn.commit()
        print(f"\nUpdated rows: {cur.rowcount}")
    finally:
        set_triggers(cur, True)

    cur.execute(
        """
        UPDATE FUTURE
        SET TRADED_FUTURES_PRICE = TRADED_FUTURES_PRICE
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
        """
    )
    conn.commit()
    print(f"Refreshed check status on {cur.rowcount} rows")

    print("\nViolations after:")
    for name, cond in CONSTRAINT_CHECKS:
        cur.execute(f"SELECT COUNT(*) FROM FUTURE WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND ({cond})")
        n = cur.fetchone()[0]
        if n:
            print(f"  {name}: {n}")

    cur.execute("SELECT COUNT(*) FROM FUTURE WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND CHECK_ERROR_NUMBER IS NOT NULL")
    print(f"\nCHECK_ERROR_NUMBER: {cur.fetchone()[0]}")

    cur.execute("SELECT COUNT(*) FROM FUTURE WHERE CONTRACT_REFERENCE LIKE 'CDC_%' AND NVL(CHECK_ERROR_STATUS,0)<>0")
    print(f"CHECK_ERROR_STATUS non-zero: {cur.fetchone()[0]}")

    cur.execute(
        """
        SELECT ROUND(MIN(NOMINAL_POSITION),2), ROUND(MAX(NOMINAL_POSITION),2),
               ROUND(SUM(NOMINAL_POSITION),2), ROUND(AVG(TRADED_FUTURES_PRICE),2)
        FROM FUTURE WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
        """
    )
    print(f"Stats (min/max/sum nominal, avg price): {cur.fetchone()}")

    cur.execute(
        """
        SELECT CONTRACT_REFERENCE, UNDERLYING_FAMILY, NOMINAL_POSITION, TRADED_FUTURES_PRICE,
               CONTRACT_MARKET_VALUE, FUTURE_DELIVERY_DATE, DISCOUNT_CURVE_NAME
        FROM FUTURE WHERE CONTRACT_REFERENCE = 'CDC_FUT_00148202'
        """
    )
    print("Sample:", cur.fetchone())

    conn.close()


if __name__ == "__main__":
    main()
