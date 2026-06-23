"""Full GL mapping extraction for CASA reco set and CDC proposal."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
OUT_DIR = Path(r"C:\Users\MehdiManjour\cdc-contract-db\data\gl_mapping")
REF_CTX = 92375
CDC_CTX = 92382
CASA_SET_ID = 262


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


def fetch_mapping(cur) -> list[dict]:
    cur.execute(
        """
        SELECT m.gaap_code, m.input_table,
               m.dimension_1, m.dimension_2, m.dimension_3, m.dimension_4, m.dimension_5,
               m.dimension_6, m.dimension_7, m.dimension_8, m.dimension_9, m.dimension_10,
               m.gl_account_code, m.gl_amount_type,
               a.account_desc, a.account_type
        FROM gl_rec_mapping m
        LEFT JOIN gl_account a
          ON a.partition_key = m.partition_key AND a.account_code = m.gl_account_code
        ORDER BY m.input_table, m.dimension_1, m.dimension_2, m.dimension_3, m.gl_account_code
        """
    )
    cols = [d[0].lower() for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def fetch_dim_defs(cur) -> list[dict]:
    cur.execute(
        """
        SELECT input_table, dimension_name, dimension_order
        FROM gl_rec_mapping_dim
        ORDER BY input_table, dimension_order
        """
    )
    return [
        {"input_table": r[0], "dimension_name": r[1], "dimension_order": r[2]}
        for r in cur.fetchall()
    ]


def cdc_keys(cur) -> dict[str, list[dict]]:
    """Distinct dimension combinations in CDC contracts."""
    out: dict[str, list[dict]] = {}

    cur.execute(
        """
        SELECT contract_type, profile, product_gl_criteria, family,
               CASE WHEN nominal < 0 THEN 'L' WHEN nominal > 0 THEN 'A' END AS side,
               COUNT(*), ROUND(SUM(ABS(nominal)),2)
        FROM loandepo WHERE contract_reference LIKE 'CDC_%'
        GROUP BY contract_type, profile, product_gl_criteria, family,
                 CASE WHEN nominal < 0 THEN 'L' WHEN nominal > 0 THEN 'A' END
        ORDER BY contract_type
        """
    )
    out["LOANDEPO"] = [
        {
            "contract_type": r[0],
            "profile": r[1],
            "product_gl_criteria": r[2],
            "family": r[3],
            "side": r[4],
            "count": r[5],
            "amount": float(r[6]),
        }
        for r in cur.fetchall()
    ]

    cur.execute(
        """
        SELECT account_type, profile, product_gl_criteria, family,
               CASE WHEN balance < 0 THEN 'L' WHEN balance > 0 THEN 'A' END AS side,
               COUNT(*), ROUND(SUM(ABS(balance)),2)
        FROM account WHERE account_reference LIKE 'CDC_%'
        GROUP BY account_type, profile, product_gl_criteria, family,
                 CASE WHEN balance < 0 THEN 'L' WHEN balance > 0 THEN 'A' END
        ORDER BY account_type
        """
    )
    out["ACCOUNT"] = [
        {
            "account_type": r[0],
            "profile": r[1],
            "product_gl_criteria": r[2],
            "family": r[3],
            "side": r[4],
            "count": r[5],
            "amount": float(r[6]),
        }
        for r in cur.fetchall()
    ]

    cur.execute(
        """
        SELECT s.security_family, sp.long_short, sp.profile, sp.product_gl_criteria, sp.family,
               COUNT(*), ROUND(SUM(sp.nominal),2)
        FROM security_positions sp
        JOIN security s ON s.security_reference = sp.security_reference
        WHERE sp.contract_reference LIKE 'CDC_%'
        GROUP BY s.security_family, sp.long_short, sp.profile, sp.product_gl_criteria, sp.family
        ORDER BY s.security_family, sp.long_short
        """
    )
    out["SECURITY_POSITIONS"] = [
        {
            "security_family": r[0],
            "long_short": r[1],
            "profile": r[2],
            "product_gl_criteria": r[3],
            "family": r[4],
            "count": r[5],
            "amount": float(r[6]),
        }
        for r in cur.fetchall()
    ]

    cur.execute(
        """
        SELECT repo_type, contract_type, product_gl_criteria, family,
               COUNT(*), ROUND(SUM(cash_nominal),2)
        FROM repo WHERE contract_reference LIKE 'CDC_%'
        GROUP BY repo_type, contract_type, product_gl_criteria, family
        """
    )
    out["REPO"] = [
        {
            "repo_type": r[0],
            "contract_type": r[1],
            "product_gl_criteria": r[2],
            "family": r[3],
            "count": r[4],
            "amount": float(r[5]),
        }
        for r in cur.fetchall()
    ]

    for table, type_col, amount_col in [
        ("SWAP", "swap_type", "pay_nominal"),
        ("OPTIONS", "contract_type", "nominal_position"),
        ("FUTURE", "contract_type", "nominal_position"),
        ("FOREX", "contract_type", "purchase_ccy_nominal"),
    ]:
        cur.execute(
            f"""
            SELECT {type_col}, product_gl_criteria, family, COUNT(*),
                   ROUND(SUM({amount_col}), 2)
            FROM {table}
            WHERE contract_reference LIKE 'CDC_%'
            GROUP BY {type_col}, product_gl_criteria, family
            """
        )
        out[table] = [
            {
                type_col: r[0],
                "product_gl_criteria": r[1],
                "family": r[2],
                "count": r[3],
                "amount": float(r[4] or 0),
            }
            for r in cur.fetchall()
        ]

    return out


def loandepo_mapping_rows(m: dict) -> bool:
    return m["input_table"] == "LOANDEPO"


def match_loandepo(m: dict, k: dict) -> bool:
    # Reference mapping uses dimension_1=contract_type, dimension_2=profile typically
    d1 = m.get("dimension_1")
    d2 = m.get("dimension_2")
    d3 = m.get("dimension_3")
    if d1 and d1 not in ("*", "@ALL") and d1 != k["contract_type"]:
        return False
    if d2 and d2 not in ("*", "@ALL") and d2 != (k["profile"] or ""):
        return False
    if d3 and d3 not in ("*", "@ALL") and d3 != (k["product_gl_criteria"] or ""):
        return False
    return True


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = connect()
    cur = conn.cursor()

    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [REF_CTX])
    dim_defs = fetch_dim_defs(cur)
    ref_mapping = fetch_mapping(cur)

    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CDC_CTX])
    cdc = cdc_keys(cur)
    cdc_mapping_count = len(fetch_mapping(cur))

    # Export reference mapping
    ref_path = OUT_DIR / "gl_rec_mapping_92375.json"
    ref_path.write_text(json.dumps(ref_mapping, indent=2, default=str), encoding="utf-8")

    dim_path = OUT_DIR / "gl_rec_mapping_dim.json"
    dim_path.write_text(json.dumps(dim_defs, indent=2), encoding="utf-8")

    # Analyze reference LOANDEPO / ACCOUNT patterns
    print(f"Reference context {REF_CTX}: {len(ref_mapping)} GL_REC_MAPPING rows")
    print(f"CDC context {CDC_CTX}: {cdc_mapping_count} GL_REC_MAPPING rows (same param data)")
    print("\nDimension definitions:")
    for d in dim_defs:
        if d["input_table"] in (
            "LOANDEPO",
            "ACCOUNT",
            "SECURITY_POSITIONS",
            "REPO",
            "SWAP",
            "FOREX",
        ):
            print(f"  {d['input_table']}: dim{d['dimension_order']} = {d['dimension_name']}")

    # Build proposal
    proposal: list[dict] = []
    gaps: list[dict] = []

    # Map security family to reference style
    sec_family_label = {
        "B": "BOND",
        "E": "EQUITY",
        "F": "FUND",
        "I": "INDEX",
    }

    for table, keys in cdc.items():
        table_mappings = [m for m in ref_mapping if m["input_table"] == table]
        for k in keys:
            matched = []
            if table == "LOANDEPO":
                matched = [m for m in table_mappings if match_loandepo(m, k)]
            elif table == "ACCOUNT":
                matched = [
                    m
                    for m in table_mappings
                    if (not m["dimension_1"] or m["dimension_1"] in ("*", "@ALL") or m["dimension_1"] == k["account_type"])
                    and (not m["dimension_2"] or m["dimension_2"] in ("*", "@ALL") or m["dimension_2"] == (k["profile"] or ""))
                ]
            elif table == "SECURITY_POSITIONS":
                sf = sec_family_label.get(k["security_family"], k["security_family"])
                ls = k["long_short"]
                matched = [
                    m
                    for m in table_mappings
                    if (not m["dimension_1"] or m["dimension_1"] in ("*", "@ALL") or m["dimension_1"] == sf)
                    and (not m["dimension_2"] or m["dimension_2"] in ("*", "@ALL") or m["dimension_2"] == ls)
                ]
            elif table == "REPO":
                matched = [m for m in table_mappings if not m["dimension_1"] or m["dimension_1"] in ("*", "@ALL")]

            entry = {
                "input_table": table,
                "cdc_key": k,
                "matched_reference_rows": len(matched),
                "proposed_accounts": [
                    {
                        "gl_account_code": m["gl_account_code"],
                        "gl_amount_type": m["gl_amount_type"],
                        "account_desc": m["account_desc"],
                        "account_type": m["account_type"],
                        "dimensions": {
                            f"dimension_{i}": m.get(f"dimension_{i}")
                            for i in range(1, 11)
                            if m.get(f"dimension_{i}")
                        },
                    }
                    for m in matched[:5]
                ],
            }
            proposal.append(entry)
            if not matched:
                gaps.append(entry)

    prop_path = OUT_DIR / "cdc_gl_mapping_proposal.json"
    prop_path.write_text(json.dumps(proposal, indent=2, default=str), encoding="utf-8")

    # CSV summary for user
    csv_path = OUT_DIR / "cdc_gl_mapping_proposal.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(
            [
                "INPUT_TABLE",
                "CDC_DIMENSIONS",
                "CONTRACTS",
                "AMOUNT_EUR",
                "MATCHED_IN_92375",
                "PROPOSED_GL_ACCOUNT",
                "GL_AMOUNT_TYPE",
                "ACCOUNT_DESC",
                "BS_SIDE",
            ]
        )
        for p in proposal:
            k = p["cdc_key"]
            dims = " | ".join(f"{a}={b}" for a, b in k.items() if a not in ("count", "amount"))
            if p["proposed_accounts"]:
                for acc in p["proposed_accounts"]:
                    w.writerow(
                        [
                            p["input_table"],
                            dims,
                            k.get("count"),
                            k.get("amount"),
                            p["matched_reference_rows"],
                            acc["gl_account_code"],
                            acc["gl_amount_type"],
                            acc["account_desc"],
                            acc["account_type"],
                        ]
                    )
            else:
                w.writerow(
                    [
                        p["input_table"],
                        dims,
                        k.get("count"),
                        k.get("amount"),
                        0,
                        "A_DEFINIR",
                        "",
                        "Pas de correspondance dans 92375",
                        "",
                    ]
                )

    print(f"\nGaps (no match in 92375): {len(gaps)}")
    for g in gaps[:15]:
        print(f"  {g['input_table']}: {g['cdc_key']}")

    print(f"\nExported:\n  {ref_path}\n  {dim_path}\n  {prop_path}\n  {csv_path}")

    # Print reference mapping summary by table
    print("\n--- Mapping 92375 (CASA) par table ---")
    from collections import Counter

    c = Counter(m["input_table"] for m in ref_mapping)
    for t, n in sorted(c.items()):
        print(f"  {t}: {n} lignes")

    conn.close()


if __name__ == "__main__":
    main()
