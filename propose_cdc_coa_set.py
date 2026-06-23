"""Propose CDC_SET configuration for ACCOUNT_SET, ACCOUNT_CONTRACT_DEF, ACCOUNT_CONTRACT."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
OUT = Path(r"C:\Users\MehdiManjour\cdc-contract-db\data\coa_mapping")
CDC_CONTEXT = 92382
PARAM_PARTITION = "S00000000141"
DATA_PARTITION = "S00000000142"
CDC_SET_ID = 8657457196564999

# COA nodes included in CDC_SET perimeter (subset of Cortex chart)
CDC_COA_NODES = [
    "ACTIONS",
    "AUTRES CREDITS - Mat",
    "AUTRES DERIVES",
    "DECOUVERTS",
    "DEPOTS A VUE",
    "EMPRUNT INTERBANCAIRES CT NCOLLAT",
    "EMPRUNT INTERBANCAIRES MLT COLLAT",
    "FX",
    "LIVRETS-ECH",
    "LORI INTERBANCAIRES-P",
    "OPCVM",
    "REPO SUR TITRES SENIOR",
    "SWAP",
    "TITRES SENIORS",
    "VENTES A DECOUVERT",
]

# Reuse existing Cortex SQL rules (global param partition, not set-specific)
REUSED_CORTEX_DEFS = [
    {
        "coa_account_name": "DEPOTS A VUE",
        "run_order": 132,
        "sql_expression": "account.account_type = 'DEPOSIGHTAUT' and balance <=0",
        "cdc_products": "ACCOUNT / DEPOSIGHTAUT",
    },
    {
        "coa_account_name": "DECOUVERTS",
        "run_order": 12,
        "sql_expression": "account.account_type = 'LOANOVERDRAF' and (dim9 in ('B1', 'B2') or dim9 is null) and (import_source != 'PNU')",
        "cdc_products": "ACCOUNT / LOANOVERDRAF",
    },
    {
        "coa_account_name": "LORI INTERBANCAIRES-P",
        "run_order": 167,
        "sql_expression": "account.account_type in ('MKTFACCTLORO','IGRPOFIAUTRE','IGRPDEPORESV','IGRPDEPOTLCR')",
        "cdc_products": "ACCOUNT / MKTFACCTLORO",
        "note": "COA_NODE chart has LORI INTERBANCAIRES-P (not LORI INTERBANCAIRES). Prod maps MKTFACCTLORO here.",
    },
    {
        "coa_account_name": "LIVRETS-ECH",
        "run_order": 146.5,
        "sql_expression": "contract_type IN ('DEPOREMUNECH','DEPOLIVREORD','DEPOLIVREJEU','DEPOLIVRETLA','DEPOCOMPTCEL','DEPOLIVRELDD','DEPOLIVRELEP','DEPOPLANSPEL','DEPOPLANSPEP')",
        "cdc_products": "LOANDEPO / DEPOPLANSPEL",
    },
    {
        "coa_account_name": "AUTRES CREDITS - Mat",
        "run_order": 10,
        "sql_expression": "contract_type IN ('LOANSEMPLOYE','LOANPERSONAL','LOANCONSAUTO','LOANREFINANC','LOANEQUIPMNT','LOANBAILMOBL','LOANEXPFINAN','LOANCASHCRED','LOANAGRICOLE','LOANPGEGARAN','LOANTRADFINA','LOANOTHERCUS','LOANSTANDBYC','LOANCARDDEFE','LOANAFFACTUR','LOANESCOMPTE','LOANOPELEASE','LOANREVOLVIN','LOANCONSFACI','TRSYPRETSPPR','LOANHOMEPPEL') and (dim9 in ('B1', 'B2') or dim9 is NULL)",
        "cdc_products": "LOANDEPO / LOANTRADFINA",
    },
    {
        "coa_account_name": "EMPRUNT INTERBANCAIRES CT NCOLLAT",
        "run_order": 173,
        "sql_expression": "contract_type = 'MKTFBORROAUT' and nvl(dim4,'n/a') <> '01' and (maturity_date-value_date) <370",
        "cdc_products": "LOANDEPO / MKTFBORROAUT (dim4 null → CT NCOLLAT)",
    },
    {
        "coa_account_name": "EMPRUNT INTERBANCAIRES MLT COLLAT",
        "run_order": 215,
        "sql_expression": "contract_type = 'MKTFBORROAUT' and dim4 = '01' and (maturity_date-value_date) >=370",
        "cdc_products": "LOANDEPO / MKTFBORROAUT (if dim4=01 and MLT)",
    },
    {
        "coa_account_name": "TITRES SENIORS",
        "run_order": 101,
        "sql_expression": "contract_type = 'SECUDETENUES' and bond.dim1 IN ('BONDSNPREF','BONDSUNSEC') and security_positions.dim2 = '99999' and security_positions.long_short = 'L'",
        "cdc_products": "SECURITY_POSITIONS / B long",
        "note": "Add long_short='L' to avoid matching short bond positions",
    },
    {
        "coa_account_name": "REPO SUR TITRES SENIOR",
        "run_order": 150,
        "sql_expression": "contract_type = 'SECUREPOREPO' and repo.dim1 = 'BONDSUNSEC'",
        "cdc_products": "REPO / SECUREPOREPO",
    },
    {
        "coa_account_name": "SWAP",
        "run_order": 269,
        "sql_expression": "contract_type in ('DERIRATESWAP','DERICCSWAPFX','DERISWAPEQIN')",
        "cdc_products": "SWAP / IRS (swap_type=DERIRATESWAP)",
    },
    {
        "coa_account_name": "FX",
        "run_order": 270,
        "sql_expression": "contract_type = 'DERIFXFORWRD'",
        "cdc_products": "FOREX / DERIFXFORWRD",
    },
]

# New CDC-specific rules (not in Cortex or adapted for CDC data shape)
NEW_CDC_DEFS = [
    {
        "coa_account_name": "ACTIONS",
        "run_order": 900.1,
        "sql_expression": "contract_type = 'SECUDETENUES' and security_positions.long_short = 'L' and equity.security_family = 'E' and security_positions.dim2 = '99999'",
        "cdc_products": "SECURITY_POSITIONS / E long (CDC uses BONDSUNSEC on dim1)",
        "reason": "Cortex rule needs equity.dim1='SHAREACTIO'; CDC positions use bond dim1 only",
    },
    {
        "coa_account_name": "OPCVM",
        "run_order": 900.2,
        "sql_expression": "contract_type = 'SECUDETENUES' and security_positions.long_short = 'L' and equity.security_family = 'F'",
        "cdc_products": "SECURITY_POSITIONS / F long",
        "reason": "Cortex rule needs equity.dim1 IN OPCVM*; CDC has BONDSUNSEC on position dim1",
    },
    {
        "coa_account_name": "VENTES A DECOUVERT",
        "run_order": 900.3,
        "sql_expression": "contract_type = 'SECUDETENUES' and security_positions.long_short = 'S' and bond.security_family = 'B'",
        "cdc_products": "SECURITY_POSITIONS / B short",
        "reason": "CDC short bonds use SECUDETENUES not SECUSHORTSAL",
    },
    {
        "coa_account_name": "AUTRES DERIVES",
        "run_order": 900.4,
        "sql_expression": "contract_type = 'OPTION' and options.underlying_family = 'E'",
        "cdc_products": "OPTIONS / equity options (UNDERLYING_FAMILY=E, sous-jacent SECURITY_FAMILY=E)",
        "reason": "Options sur sous-jacents equity (ex-indices CDC_IDX_* migrés I->E)",
    },
    {
        "coa_account_name": "AUTRES DERIVES",
        "run_order": 900.5,
        "sql_expression": "contract_type = 'FUTURE' and future.underlying_family = 'E'",
        "cdc_products": "FUTURE / equity futures (UNDERLYING_FAMILY=E)",
        "reason": "Futures sur sous-jacents equity (ex-indices CDC_IDX_* migrés I->E)",
    },
    {
        "coa_account_name": "SWAP",
        "run_order": 900.6,
        "sql_expression": "contract_type = 'IRS' and swap.swap_type = 'DERIRATESWAP'",
        "cdc_products": "SWAP / IRS (contract_type=IRS in CDC)",
        "reason": "CDC SWAP rows have contract_type='IRS' not DERIRATESWAP",
    },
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


def map_cdc_contract(table_name: str, row: dict) -> str:
    """Deterministic COA mapping for CDC contracts (mirrors proposed SQL rules)."""
    ct = row.get("contract_type")
    if table_name == "ACCOUNT":
        at = row.get("account_type")
        if at == "DEPOSIGHTAUT":
            return "DEPOTS A VUE"
        if at == "LOANOVERDRAF":
            return "DECOUVERTS"
        if at == "MKTFACCTLORO":
            return "LORI INTERBANCAIRES-P"
    if table_name == "LOANDEPO":
        if ct == "DEPOPLANSPEL":
            return "LIVRETS-ECH"
        if ct == "LOANTRADFINA":
            return "AUTRES CREDITS - Mat"
        if ct == "MKTFBORROAUT":
            dim4 = row.get("dim4")
            days = row.get("days_to_maturity") or 0
            if dim4 == "01" and days >= 370:
                return "EMPRUNT INTERBANCAIRES MLT COLLAT"
            return "EMPRUNT INTERBANCAIRES CT NCOLLAT"
    if table_name == "SECURITY_POSITIONS":
        fam = row.get("security_family")
        ls = row.get("long_short")
        if fam == "B" and ls == "L":
            return "TITRES SENIORS"
        if fam == "E" and ls == "L":
            return "ACTIONS"
        if fam == "F" and ls == "L":
            return "OPCVM"
        if fam == "B" and ls == "S":
            return "VENTES A DECOUVERT"
    if table_name == "REPO" and ct == "SECUREPOREPO":
        return "REPO SUR TITRES SENIOR"
    if table_name == "SWAP":
        return "SWAP"
    if table_name == "FOREX" and ct == "DERIFXFORWRD":
        return "FX"
    if table_name == "SECURITY":
        if row.get("security_family") == "E":
            return "ACTIONS"
    if table_name == "OPTIONS" and ct == "OPTION":
        if row.get("underlying_family") == "E":
            return "AUTRES DERIVES"
    if table_name == "FUTURE" and ct == "FUTURE":
        if row.get("underlying_family") == "E":
            return "AUTRES DERIVES"
    return "UNMAPPED"


def fetch_cdc_contracts(cur) -> list[dict]:
    contracts: list[dict] = []

    cur.execute(
        """
        SELECT 'SECURITY', security_reference, security_family, NULL, NULL, NULL
        FROM security
        WHERE partition_key = :pk
          AND security_reference LIKE 'CDC_IDX%'
          AND security_family = 'E'
        """,
        {"pk": DATA_PARTITION},
    )
    for table_name, ref, fam, _, _, _ in cur.fetchall():
        contracts.append(
            {
                "table_name": table_name,
                "contract_ref": ref,
                "security_family": fam,
            }
        )

    cur.execute(
        """
        SELECT 'ACCOUNT', account_reference, account_type, NULL, NULL, NULL
        FROM account
        WHERE partition_key = :pk AND account_reference LIKE 'CDC_%'
        """,
        {"pk": DATA_PARTITION},
    )
    for table_name, ref, account_type, _, _, _ in cur.fetchall():
        contracts.append(
            {"table_name": table_name, "contract_ref": ref, "account_type": account_type}
        )

    cur.execute(
        """
        SELECT 'LOANDEPO', contract_reference, contract_type, dim4,
               (maturity_date - value_date) days_to_maturity
        FROM loandepo
        WHERE partition_key = :pk AND contract_reference LIKE 'CDC_%'
        """,
        {"pk": DATA_PARTITION},
    )
    for table_name, ref, ct, dim4, days in cur.fetchall():
        contracts.append(
            {
                "table_name": table_name,
                "contract_ref": ref,
                "contract_type": ct,
                "dim4": dim4,
                "days_to_maturity": int(days) if days is not None else None,
            }
        )

    cur.execute(
        """
        SELECT 'SECURITY_POSITIONS', sp.contract_reference, sp.contract_type,
               s.security_family, sp.long_short
        FROM security_positions sp
        JOIN security s ON s.security_reference = sp.security_reference
                       AND s.partition_key = sp.partition_key
        WHERE sp.partition_key = :pk AND sp.contract_reference LIKE 'CDC_%'
        """,
        {"pk": DATA_PARTITION},
    )
    for table_name, ref, ct, fam, ls in cur.fetchall():
        contracts.append(
            {
                "table_name": table_name,
                "contract_ref": ref,
                "contract_type": ct,
                "security_family": fam,
                "long_short": ls,
            }
        )

    for table_name, sql in [
        (
            "REPO",
            """
            SELECT contract_reference, contract_type
            FROM repo WHERE partition_key = :pk AND contract_reference LIKE 'CDC_%'
            """,
        ),
        (
            "SWAP",
            """
            SELECT contract_reference, contract_type
            FROM swap WHERE partition_key = :pk AND contract_reference LIKE 'CDC_%'
            """,
        ),
        (
            "FOREX",
            """
            SELECT contract_reference, contract_type
            FROM forex WHERE partition_key = :pk AND contract_reference LIKE 'CDC_%'
            """,
        ),
        (
            "OPTIONS",
            """
            SELECT contract_reference, contract_type, underlying_family
            FROM options WHERE partition_key = :pk AND contract_reference LIKE 'CDC_%'
            """,
        ),
        (
            "FUTURE",
            """
            SELECT contract_reference, contract_type, underlying_family
            FROM future WHERE partition_key = :pk AND contract_reference LIKE 'CDC_%'
            """,
        ),
    ]:
        cur.execute(sql, {"pk": DATA_PARTITION})
        if table_name in ("OPTIONS", "FUTURE"):
            for ref, ct, uf in cur.fetchall():
                contracts.append(
                    {
                        "table_name": table_name,
                        "contract_ref": ref,
                        "contract_type": ct,
                        "underlying_family": uf,
                    }
                )
        else:
            for ref, ct in cur.fetchall():
                contracts.append(
                    {"table_name": table_name, "contract_ref": ref, "contract_type": ct}
                )

    return contracts


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    account_set = {
        "partition_key": PARAM_PARTITION,
        "account_set_id": CDC_SET_ID,
        "account_set_name": "CDC_SET",
        "description": "CDC balanced portfolio (140k contracts, MM_DB1 RD 2024-06-30)",
        "reference": "Modelled on Cortex set (account_set_name='Cortex')",
    }

    account_set_items = [
        {
            "partition_key": PARAM_PARTITION,
            "account_set_id": CDC_SET_ID,
            "coa_node_name": node,
        }
        for node in sorted(CDC_COA_NODES)
    ]

    all_defs = []
    for d in REUSED_CORTEX_DEFS:
        all_defs.append({**d, "is_valid": "T", "source": "CORTEX_REUSE"})
    for d in NEW_CDC_DEFS:
        all_defs.append({**d, "is_valid": "T", "source": "CDC_NEW"})

    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CDC_CONTEXT])
    contracts = fetch_cdc_contracts(cur)
    conn.close()

    account_contract_rows = []
    group_counts: Counter = Counter()
    for c in contracts:
        coa = map_cdc_contract(c["table_name"], c)
        group_counts[(c["table_name"], coa)] += 1
        account_contract_rows.append(
            {
                "partition_key": PARAM_PARTITION,
                "table_name": c["table_name"],
                "contract_ref": c["contract_ref"],
                "partition_key_data": DATA_PARTITION,
                "coa_account_name": coa,
                "import_source": "DB_IMPORT",
            }
        )

    proposal = {
        "account_set": account_set,
        "account_set_items": account_set_items,
        "account_contract_def": {
            "reused_from_cortex": REUSED_CORTEX_DEFS,
            "new_cdc_rules": NEW_CDC_DEFS,
            "note": (
                "ACCOUNT_CONTRACT_DEF is global (not linked to ACCOUNT_SET_ID). "
                "CDC_SET perimeter is enforced via ACCOUNT_SET_ITEM COA nodes + "
                "ACCOUNT_CONTRACT explicit rows."
            ),
        },
        "account_contract_summary": {
            "total_rows": len(account_contract_rows),
            "by_table_and_coa": [
                {"table_name": k[0], "coa_account_name": k[1], "count": v}
                for k, v in sorted(group_counts.items())
            ],
        },
        "index_mapping": [
            {
                "product": "Equity underlyings (ex-index)",
                "table_name": "SECURITY",
                "filter": "security_family='E' AND CDC_IDX_*",
                "count": group_counts.get(("SECURITY", "ACTIONS"), 0),
                "coa_account_name": "ACTIONS",
            },
            {
                "product": "Equity options",
                "table_name": "OPTIONS",
                "filter": "underlying_family='E'",
                "count": group_counts.get(("OPTIONS", "AUTRES DERIVES"), 0),
                "coa_account_name": "AUTRES DERIVES",
            },
            {
                "product": "Equity futures",
                "table_name": "FUTURE",
                "filter": "underlying_family='E'",
                "count": group_counts.get(("FUTURE", "AUTRES DERIVES"), 0),
                "coa_account_name": "AUTRES DERIVES",
            },
        ],
    }

    (OUT / "cdc_set_proposal.json").write_text(
        json.dumps(proposal, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    with (OUT / "cdc_account_contract_sample.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "partition_key",
                "table_name",
                "contract_ref",
                "partition_key_data",
                "coa_account_name",
                "import_source",
            ],
        )
        w.writeheader()
        for row in account_contract_rows[:50]:
            w.writerow(row)

    with (OUT / "cdc_account_contract_all.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "partition_key",
                "table_name",
                "contract_ref",
                "partition_key_data",
                "coa_account_name",
                "import_source",
            ],
        )
        w.writeheader()
        w.writerows(account_contract_rows)

    print("=== CDC_SET proposal ===")
    print(f"ACCOUNT_SET: {account_set['account_set_name']} id={CDC_SET_ID}")
    print(f"ACCOUNT_SET_ITEM: {len(account_set_items)} COA nodes")
    print(f"ACCOUNT_CONTRACT_DEF: {len(REUSED_CORTEX_DEFS)} reused + {len(NEW_CDC_DEFS)} new")
    print(f"ACCOUNT_CONTRACT: {len(account_contract_rows)} rows")
    print("\nMapping distribution:")
    for (table_name, coa), count in sorted(group_counts.items()):
        print(f"  {table_name:20} -> {coa:40} {count:>7,}")
    unmapped = sum(1 for r in account_contract_rows if r["coa_account_name"] == "UNMAPPED")
    print(f"\nUnmapped: {unmapped}")
    print(f"\nWritten: {OUT / 'cdc_set_proposal.json'}")
    print(f"Written: {OUT / 'cdc_account_contract_all.csv'}")


if __name__ == "__main__":
    main()
