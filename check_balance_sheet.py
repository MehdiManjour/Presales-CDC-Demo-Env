"""Verify CDC balance sheet totals in Oracle context 92382."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382
TARGET_BS = 170_000_000_000
TARGET_CONTRACTS = 140_000

# Account / loandepo type classification
ACCOUNT_LIABILITY_TYPES = {"DEPOSIGHTAUT", "MKTFACCTLORO"}
ACCOUNT_ASSET_TYPES = {"LOANOVERDRAF"}

LOANDEPO_LIABILITY_TYPES = {"DEPOPLANSPEL", "MKTFBORROAUT"}
LOANDEPO_ASSET_TYPES = {"LOANTRADFINA"}


def sql_in(values) -> str:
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


def bn(x: float) -> str:
    return f"€{x/1e9:.4f}B ({x:,.0f})"


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    print(f"=== CDC Balance Sheet Check (context {CONTEXT_ID}) ===\n")

    # Row counts per table
    tables = [
        ("SECURITY", "SECURITY_REFERENCE LIKE 'CDC_%'"),
        ("SECURITY_POSITIONS", "CONTRACT_REFERENCE LIKE 'CDC_%' OR SECURITY_REFERENCE LIKE 'CDC_%'"),
        ("LOANDEPO", "CONTRACT_REFERENCE LIKE 'CDC_%'"),
        ("ACCOUNT", "ACCOUNT_REFERENCE LIKE 'CDC_%'"),
        ("REPO", "CONTRACT_REFERENCE LIKE 'CDC_%'"),
        ("OPTIONS", "CONTRACT_REFERENCE LIKE 'CDC_%'"),
        ("SWAP", "CONTRACT_REFERENCE LIKE 'CDC_%'"),
        ("FUTURE", "CONTRACT_REFERENCE LIKE 'CDC_%'"),
        ("FOREX", "CONTRACT_REFERENCE LIKE 'CDC_%'"),
    ]
    print("--- Row counts (CDC rows in DB) ---")
    for table, where in tables:
        try:
            cur.execute(f"SELECT COUNT(*) FROM {table} WHERE {where}")
            print(f"  {table:22} {cur.fetchone()[0]:>8,}")
        except oracledb.Error as e:
            print(f"  {table:22} ERROR: {e}")

    assets = 0.0
    liabilities = 0.0
    contracts = 0

    # LOANDEPO
    print("\n--- LOANDEPO ---")
    cur.execute(
        """
        SELECT CONTRACT_TYPE,
               COUNT(*),
               SUM(NOMINAL),
               SUM(CASE WHEN NOMINAL < 0 THEN 1 ELSE 0 END) AS NEG,
               SUM(CASE WHEN NOMINAL = 0 OR NOMINAL IS NULL THEN 1 ELSE 0 END) AS ZERO
        FROM LOANDEPO
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
        GROUP BY CONTRACT_TYPE
        ORDER BY CONTRACT_TYPE
        """
    )
    ld_asset = ld_liab = 0.0
    ld_count = 0
    for ctype, cnt, total, neg, zero in cur.fetchall():
        total = float(total or 0)
        ld_count += cnt
        side = "?"
        if ctype in LOANDEPO_LIABILITY_TYPES:
            side = "liability"
            ld_liab += abs(total)
            liabilities += abs(total)
        elif ctype in LOANDEPO_ASSET_TYPES:
            side = "asset"
            ld_asset += abs(total)
            assets += abs(total)
        print(f"  {ctype}: {cnt:,} rows, sum={bn(total)}, neg={neg}, zero={zero} -> {side}")
    contracts += ld_count
    print(f"  LOANDEPO subtotal: assets={bn(ld_asset)}, liabilities={bn(ld_liab)}, contracts={ld_count:,}")

    # ACCOUNT
    print("\n--- ACCOUNT ---")
    cur.execute(
        """
        SELECT ACCOUNT_TYPE,
               COUNT(*),
               SUM(BALANCE),
               SUM(CASE WHEN BALANCE < 0 THEN 1 ELSE 0 END) AS NEG,
               SUM(CASE WHEN BALANCE = 0 OR BALANCE IS NULL THEN 1 ELSE 0 END) AS ZERO
        FROM ACCOUNT
        WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
        GROUP BY ACCOUNT_TYPE
        ORDER BY ACCOUNT_TYPE
        """
    )
    acc_asset = acc_liab = 0.0
    acc_count = 0
    for atype, cnt, total, neg, zero in cur.fetchall():
        total = float(total or 0)
        acc_count += cnt
        side = "?"
        if atype in ACCOUNT_LIABILITY_TYPES:
            side = "liability"
            acc_liab += abs(total)
            liabilities += abs(total)
        elif atype in ACCOUNT_ASSET_TYPES:
            side = "asset"
            acc_asset += abs(total)
            assets += abs(total)
        print(f"  {atype}: {cnt:,} rows, sum={bn(total)}, neg={neg}, zero={zero} -> {side}")
    contracts += acc_count
    print(f"  ACCOUNT subtotal: assets={bn(acc_asset)}, liabilities={bn(acc_liab)}, contracts={acc_count:,}")

    # SECURITY_POSITIONS (long = asset, short bond issues = liability)
    print("\n--- SECURITY_POSITIONS ---")
    try:
        cur.execute(
            """
            SELECT LONG_SHORT, COUNT(*), SUM(NOMINAL),
                   SUM(CASE WHEN NOMINAL < 0 THEN 1 ELSE 0 END)
            FROM SECURITY_POSITIONS
            WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
            GROUP BY LONG_SHORT
            """
        )
        sp_count = 0
        for ls, cnt, total, neg in cur.fetchall():
            total = float(total or 0)
            sp_count += cnt
            if ls == "L":
                assets += abs(total)
                print(f"  LONG: {cnt:,} rows, {bn(total)}, neg={neg}")
            elif ls == "S":
                liabilities += abs(total)
                print(f"  SHORT: {cnt:,} rows, {bn(total)}, neg={neg}")
            else:
                print(f"  {ls}: {cnt:,} rows, {bn(total)}")
        contracts += sp_count
        print(f"  SECURITY_POSITIONS contracts: {sp_count:,}")
    except oracledb.Error as e:
        print(f"  Not in DB or error: {e}")

    # REPO (liability)
    print("\n--- REPO ---")
    try:
        cur.execute(
            """
            SELECT COUNT(*), SUM(CASH_NOMINAL),
                   SUM(CASE WHEN CASH_NOMINAL < 0 THEN 1 ELSE 0 END)
            FROM REPO WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
            """
        )
        cnt, total, neg = cur.fetchone()
        if cnt:
            total = float(total or 0)
            liabilities += abs(total)
            contracts += cnt
            print(f"  {cnt:,} rows, {bn(total)}, neg={neg}")
    except oracledb.Error as e:
        print(f"  Not in DB: {e}")

    # Derivatives (informational, excluded from BS in generator)
    print("\n--- Derivatives (excluded from BS totals in design) ---")
    for table, col in [
        ("SWAP", "PAY_NOMINAL"),
        ("OPTIONS", "NOMINAL_POSITION"),
        ("FUTURE", "NOMINAL_POSITION"),
        ("FOREX", "PURCHASE_CCY_NOMINAL"),
    ]:
        try:
            cur.execute(
                f"""
                SELECT COUNT(*), SUM({col})
                FROM {table} WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
                """
            )
            cnt, total = cur.fetchone()
            if cnt:
                contracts += cnt
                print(f"  {table}: {cnt:,} rows, sum({col})={bn(float(total or 0))}")
        except oracledb.Error:
            print(f"  {table}: not loaded / column missing")

    print("\n=== BALANCE SHEET SUMMARY (loaded CDC data in DB) ===")
    print(f"  Total assets:      {bn(assets)}")
    print(f"  Total liabilities: {bn(liabilities)}")
    print(f"  Gap (A - L):       {bn(assets - liabilities)}")
    print(f"  Target each side:  {bn(TARGET_BS)}")
    print(f"  Asset gap vs 170B: {bn(assets - TARGET_BS)}")
    print(f"  Liability gap:     {bn(liabilities - TARGET_BS)}")
    print(f"  Contract count:    {contracts:,} (target {TARGET_CONTRACTS:,})")

    # Sign issues (liabilities negative, assets positive)
    print("\n--- Sign convention (liabilities < 0, assets > 0) ---")
    cur.execute(
        f"""
        SELECT COUNT(*) FROM LOANDEPO
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
          AND (
            (CONTRACT_TYPE IN ({sql_in(LOANDEPO_LIABILITY_TYPES)}) AND (NOMINAL IS NULL OR NOMINAL >= 0))
            OR (CONTRACT_TYPE IN ({sql_in(LOANDEPO_ASSET_TYPES)}) AND (NOMINAL IS NULL OR NOMINAL <= 0))
          )
        """
    )
    print(f"  LOANDEPO rows with wrong sign: {cur.fetchone()[0]}")
    cur.execute(
        f"""
        SELECT COUNT(*) FROM ACCOUNT
        WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
          AND (
            (ACCOUNT_TYPE IN ({sql_in(ACCOUNT_LIABILITY_TYPES)}) AND (BALANCE IS NULL OR BALANCE >= 0))
            OR (ACCOUNT_TYPE IN ({sql_in(ACCOUNT_ASSET_TYPES)}) AND (BALANCE IS NULL OR BALANCE <= 0))
          )
        """
    )
    print(f"  ACCOUNT rows with wrong sign: {cur.fetchone()[0]}")

    # Compare to CSV/files if only partial load
    print("\n--- Expected from population_summary.json (all products, files) ---")
    summary_path = Path(__file__).parent / "data" / "population_summary.json"
    if summary_path.exists():
        s = json.loads(summary_path.read_text())
        exp_a = sum(p["actual_notional_eur"] for p in s["products"] if p["category"] == "asset")
        exp_l = sum(p["actual_notional_eur"] for p in s["products"] if p["category"] == "liability")
        print(f"  File-based assets:      {bn(exp_a)}")
        print(f"  File-based liabilities: {bn(exp_l)}")
        print(f"  File-based contracts:   {s['actual_contracts']:,}")

    conn.close()


if __name__ == "__main__":
    main()
