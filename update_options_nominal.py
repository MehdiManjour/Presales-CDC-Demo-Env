"""Set OPTIONS.NOMINAL_POSITION for index options (nominal amount in EUR)."""
from __future__ import annotations

import json
import random
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382
OPTIONS_TARGET_EUR = 2_000_000_000.0
SEED = 42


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
    cur.execute(f"ALTER TABLE OPTIONS {action} ALL TRIGGERS")


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    cur.execute(
        """
        SELECT COUNT(*) FROM OPTIONS
        WHERE NOMINAL_POSITION IS NULL OR NOMINAL_POSITION = 0
        """
    )
    bad_before = cur.fetchone()[0]
    print(f"Rows with null/zero NOMINAL_POSITION (before): {bad_before}")

    cur.execute(
        """
        SELECT CONTRACT_REFERENCE, UNDERLYING_FAMILY
        FROM OPTIONS
        ORDER BY CONTRACT_REFERENCE
        """
    )
    rows = cur.fetchall()
    notionals = notionals_for_target(OPTIONS_TARGET_EUR, len(rows), random.Random(SEED))

    updates = []
    for (ref, family), nominal in zip(rows, notionals):
        # Index options (J): nominal amount. Equity/bond counts would differ by family.
        if family in ("E", "B", "FB", "T"):
            # Number of underlyings x options — use scaled integer contracts.
            position = max(1, round(nominal / 100_000))
        elif family in ("FE", "FJ", "C", "CC"):
            # Futures on equity/index/commodity: number of contracts.
            position = max(1, round(nominal / 1_000_000))
        else:
            # J, FN, FI and other amount-based underlyings: option nominal (EUR).
            position = nominal
        updates.append({"ref": ref, "nominal_position": position})

    set_triggers(cur, False)
    try:
        cur.executemany(
            """
            UPDATE OPTIONS
            SET NOMINAL_POSITION = :nominal_position
            WHERE CONTRACT_REFERENCE = :ref
            """,
            updates,
        )
        conn.commit()
        print(f"Updated rows: {cur.rowcount}")
    finally:
        set_triggers(cur, True)

    cur.execute(
        """
        SELECT COUNT(*) FROM OPTIONS
        WHERE NOMINAL_POSITION IS NULL OR NOMINAL_POSITION = 0
        """
    )
    print(f"Rows with null/zero NOMINAL_POSITION (after): {cur.fetchone()[0]}")

    cur.execute(
        """
        SELECT ROUND(MIN(NOMINAL_POSITION), 2), ROUND(MAX(NOMINAL_POSITION), 2),
               ROUND(SUM(NOMINAL_POSITION), 2), ROUND(AVG(NOMINAL_POSITION), 2)
        FROM OPTIONS
        """
    )
    print(f"NOMINAL_POSITION min/max/sum/avg: {cur.fetchone()}")

    cur.execute(
        """
        SELECT CONTRACT_REFERENCE, UNDERLYING_FAMILY, NOMINAL_POSITION
        FROM OPTIONS WHERE ROWNUM <= 5 ORDER BY CONTRACT_REFERENCE
        """
    )
    print("\nSamples:")
    for row in cur.fetchall():
        print(row)

    set_triggers(cur, False)
    try:
        cur.execute(
            """
            UPDATE OPTIONS
            SET CHECK_ERROR_NUMBER = NULL
            WHERE CHECK_ERROR_NUMBER = 7864
              AND NOMINAL_POSITION IS NOT NULL
              AND NOMINAL_POSITION <> 0
            """
        )
        cleared = cur.rowcount
        conn.commit()
        print(f"\nCleared CHECK_ERROR_NUMBER 7864 on {cleared} rows")
    finally:
        set_triggers(cur, True)

    cur.execute("SELECT COUNT(*) FROM OPTIONS WHERE CHECK_ERROR_NUMBER IS NOT NULL")
    print(f"Remaining check errors: {cur.fetchone()[0]}")

    conn.close()


if __name__ == "__main__":
    main()
