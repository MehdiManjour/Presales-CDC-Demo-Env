"""Fix LOANDEPO/ACCOUNT sign convention: liabilities negative, assets positive."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382

LOANDEPO_LIABILITY = ("DEPOPLANSPEL", "MKTFBORROAUT")
LOANDEPO_ASSET = ("LOANTRADFINA",)
ACCOUNT_LIABILITY = ("DEPOSIGHTAUT", "MKTFACCTLORO")
ACCOUNT_ASSET = ("LOANOVERDRAF",)


def sql_in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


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


def set_triggers(cur, table: str, enable: bool) -> None:
    action = "ENABLE" if enable else "DISABLE"
    cur.execute(f"ALTER TABLE {table} {action} ALL TRIGGERS")


def count_bad_signs(cur) -> dict[str, int]:
    counts = {}
    cur.execute(
        f"""
        SELECT COUNT(*) FROM LOANDEPO
        WHERE (
            (CONTRACT_TYPE IN ({sql_in(LOANDEPO_LIABILITY)})
             AND (NOMINAL IS NULL OR NOMINAL >= 0
                  OR OUTSTANDING IS NULL OR OUTSTANDING >= 0))
            OR (CONTRACT_TYPE IN ({sql_in(LOANDEPO_ASSET)})
                AND (NOMINAL IS NULL OR NOMINAL <= 0
                     OR OUTSTANDING IS NULL OR OUTSTANDING <= 0))
          )
        """
    )
    counts["loandepo"] = cur.fetchone()[0]
    cur.execute(
        f"""
        SELECT COUNT(*) FROM ACCOUNT
        WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
          AND (
            (ACCOUNT_TYPE IN ({sql_in(ACCOUNT_LIABILITY)}) AND (BALANCE IS NULL OR BALANCE >= 0))
            OR (ACCOUNT_TYPE IN ({sql_in(ACCOUNT_ASSET)}) AND (BALANCE IS NULL OR BALANCE <= 0))
          )
        """
    )
    counts["account"] = cur.fetchone()[0]
    return counts


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    before = count_bad_signs(cur)
    print(f"Bad signs before: LOANDEPO={before['loandepo']}, ACCOUNT={before['account']}")

    for table in ("LOANDEPO", "ACCOUNT"):
        set_triggers(cur, table, False)
    try:
        cur.execute(
            f"""
            UPDATE LOANDEPO
            SET NOMINAL = -ABS(NOMINAL),
                OUTSTANDING = -ABS(OUTSTANDING)
            WHERE CONTRACT_TYPE IN ({sql_in(LOANDEPO_LIABILITY)})
            """
        )
        ld_liab = cur.rowcount
        cur.execute(
            f"""
            UPDATE LOANDEPO
            SET NOMINAL = ABS(NOMINAL),
                OUTSTANDING = ABS(OUTSTANDING)
            WHERE CONTRACT_TYPE IN ({sql_in(LOANDEPO_ASSET)})
            """
        )
        ld_asset = cur.rowcount
        cur.execute(
            f"""
            UPDATE ACCOUNT
            SET BALANCE = -ABS(BALANCE)
            WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
              AND ACCOUNT_TYPE IN ({sql_in(ACCOUNT_LIABILITY)})
            """
        )
        acc_liab = cur.rowcount
        cur.execute(
            f"""
            UPDATE ACCOUNT
            SET BALANCE = ABS(BALANCE)
            WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
              AND ACCOUNT_TYPE IN ({sql_in(ACCOUNT_ASSET)})
            """
        )
        acc_asset = cur.rowcount
        conn.commit()
        print(
            f"Updated: LOANDEPO liabilities={ld_liab}, assets={ld_asset}; "
            f"ACCOUNT liabilities={acc_liab}, assets={acc_asset}"
        )
    finally:
        for table in ("LOANDEPO", "ACCOUNT"):
            set_triggers(cur, table, True)

    after = count_bad_signs(cur)
    print(f"Bad signs after: LOANDEPO={after['loandepo']}, ACCOUNT={after['account']}")

    cur.execute(
        """
        SELECT CONTRACT_TYPE, COUNT(*), SUM(NOMINAL), SUM(OUTSTANDING),
               MIN(NOMINAL), MAX(NOMINAL), MIN(OUTSTANDING), MAX(OUTSTANDING)
        FROM LOANDEPO
        GROUP BY CONTRACT_TYPE ORDER BY CONTRACT_TYPE
        """
    )
    print("\nLOANDEPO after update:")
    for row in cur.fetchall():
        print(f"  {row}")

    cur.execute(
        """
        SELECT ACCOUNT_TYPE, COUNT(*), SUM(BALANCE),
               MIN(BALANCE), MAX(BALANCE)
        FROM ACCOUNT WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
        GROUP BY ACCOUNT_TYPE ORDER BY ACCOUNT_TYPE
        """
    )
    print("\nACCOUNT after update:")
    for row in cur.fetchall():
        print(f"  {row}")

    conn.close()


if __name__ == "__main__":
    main()
