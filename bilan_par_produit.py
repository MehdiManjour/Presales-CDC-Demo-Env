"""Bilan CDC par type de produit / actif-passif / contract type (context 92382)."""
from __future__ import annotations

import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
CONTEXT_ID = 92382

LOANDEPO_LIAB = ("DEPOPLANSPEL", "MKTFBORROAUT")
LOANDEPO_ASSET = ("LOANTRADFINA",)
ACCOUNT_LIAB = ("DEPOSIGHTAUT", "MKTFACCTLORO")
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


def bn(x: float) -> str:
    sign = "-" if x < 0 else ""
    return f"{sign}€{abs(x)/1e9:.4f} Md"


def pct(part: float, total: float) -> str:
    if total == 0:
        return "0.0%"
    return f"{100 * abs(part) / abs(total):.1f}%"


def main():
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    rows: list[dict] = []

    # LOANDEPO
    cur.execute(
        f"""
        SELECT CONTRACT_TYPE, COUNT(*), SUM(NOMINAL)
        FROM LOANDEPO
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
        GROUP BY CONTRACT_TYPE
        ORDER BY CONTRACT_TYPE
        """
    )
    for ctype, cnt, total in cur.fetchall():
        total = float(total or 0)
        if ctype in LOANDEPO_LIAB:
            side, bilan_side = "Passif", "liability"
        elif ctype in LOANDEPO_ASSET:
            side, bilan_side = "Actif", "asset"
        else:
            side, bilan_side = "?", "?"
        rows.append(
            {
                "produit": "LOANDEPO",
                "bilan": side,
                "contract_type": ctype,
                "contrats": cnt,
                "montant_signe": total,
                "montant_bilan": abs(total),
                "categorie": bilan_side,
            }
        )

    # ACCOUNT
    cur.execute(
        """
        SELECT ACCOUNT_TYPE, COUNT(*), SUM(BALANCE)
        FROM ACCOUNT
        WHERE ACCOUNT_REFERENCE LIKE 'CDC_%'
        GROUP BY ACCOUNT_TYPE
        ORDER BY ACCOUNT_TYPE
        """
    )
    for atype, cnt, total in cur.fetchall():
        total = float(total or 0)
        if atype in ACCOUNT_LIAB:
            side, bilan_side = "Passif", "liability"
        elif atype in ACCOUNT_ASSET:
            side, bilan_side = "Actif", "asset"
        else:
            side, bilan_side = "?", "?"
        rows.append(
            {
                "produit": "ACCOUNT",
                "bilan": side,
                "contract_type": atype,
                "contrats": cnt,
                "montant_signe": total,
                "montant_bilan": abs(total),
                "categorie": bilan_side,
            }
        )

    # SECURITY_POSITIONS
    cur.execute(
        """
        SELECT
            CASE LONG_SHORT WHEN 'L' THEN 'POSITION_LONGUE' ELSE 'POSITION_COURTE' END,
            LONG_SHORT,
            COUNT(*),
            SUM(NOMINAL)
        FROM SECURITY_POSITIONS
        WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
        GROUP BY LONG_SHORT
        ORDER BY LONG_SHORT DESC
        """
    )
    for label, ls, cnt, total in cur.fetchall():
        total = float(total or 0)
        side = "Actif" if ls == "L" else "Passif"
        rows.append(
            {
                "produit": "SECURITY_POSITIONS",
                "bilan": side,
                "contract_type": label,
                "contrats": cnt,
                "montant_signe": total,
                "montant_bilan": abs(total),
                "categorie": "asset" if ls == "L" else "liability",
            }
        )

    # REPO
    cur.execute(
        """
        SELECT COUNT(*), SUM(CASH_NOMINAL)
        FROM REPO WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
        """
    )
    cnt, total = cur.fetchone()
    if cnt:
        total = float(total or 0)
        rows.append(
            {
                "produit": "REPO",
                "bilan": "Passif",
                "contract_type": "REPO",
                "contrats": cnt,
                "montant_signe": total,
                "montant_bilan": abs(total),
                "categorie": "liability",
            }
        )

    # Dérivés (hors bilan, informatif)
    deriv = []
    for table, ctype_col, amount_col, ctype_val in [
        ("SWAP", "CONTRACT_TYPE", "PAY_NOMINAL", None),
        ("OPTIONS", "CONTRACT_TYPE", "NOMINAL_POSITION", None),
        ("FUTURE", "CONTRACT_TYPE", "NOMINAL_POSITION", None),
        ("FOREX", "CONTRACT_TYPE", "PURCHASE_CCY_NOMINAL", None),
    ]:
        cur.execute(
            f"""
            SELECT {ctype_col}, COUNT(*), SUM({amount_col})
            FROM {table}
            WHERE CONTRACT_REFERENCE LIKE 'CDC_%'
            GROUP BY {ctype_col}
            ORDER BY {ctype_col}
            """
        )
        for ctype, c, t in cur.fetchall():
            deriv.append(
                {
                    "produit": table,
                    "contract_type": ctype or table,
                    "contrats": c,
                    "montant": float(t or 0),
                }
            )

    conn.close()

    assets = [r for r in rows if r["categorie"] == "asset"]
    liabilities = [r for r in rows if r["categorie"] == "liability"]
    total_actif = sum(r["montant_bilan"] for r in assets)
    total_passif = sum(r["montant_bilan"] for r in liabilities)

    print("=" * 90)
    print(f"BILAN CDC — Contexte {CONTEXT_ID} — Date de reporting : 2024-06-30")
    print("=" * 90)
    print()
    print(f"{'ACTIF':^90}")
    print("-" * 90)
    print(f"{'Produit':<22} {'Type contrat':<22} {'Contrats':>10} {'Montant signé':>18} {'Montant bilan':>18}")
    print("-" * 90)
    for r in sorted(assets, key=lambda x: (-x["montant_bilan"], x["produit"])):
        print(
            f"{r['produit']:<22} {r['contract_type']:<22} {r['contrats']:>10,} "
            f"{bn(r['montant_signe']):>18} {bn(r['montant_bilan']):>18}"
        )
    print("-" * 90)
    print(f"{'TOTAL ACTIF':<54} {sum(r['contrats'] for r in assets):>10,} {'':>18} {bn(total_actif):>18}")
    print()
    print(f"{'PASSIF':^90}")
    print("-" * 90)
    print(f"{'Produit':<22} {'Type contrat':<22} {'Contrats':>10} {'Montant signé':>18} {'Montant bilan':>18}")
    print("-" * 90)
    for r in sorted(liabilities, key=lambda x: (-x["montant_bilan"], x["produit"])):
        print(
            f"{r['produit']:<22} {r['contract_type']:<22} {r['contrats']:>10,} "
            f"{bn(r['montant_signe']):>18} {bn(r['montant_bilan']):>18}"
        )
    print("-" * 90)
    print(
        f"{'TOTAL PASSIF':<54} {sum(r['contrats'] for r in liabilities):>10,} "
        f"{'':>18} {bn(total_passif):>18}"
    )
    print()
    print("=" * 90)
    ecart = total_actif - total_passif
    print(f"Écart Actif − Passif : {bn(ecart)}")
    print(f"Contrats bilan       : {sum(r['contrats'] for r in rows):,}")
    print("=" * 90)

    # Synthèse par produit
    print()
    print("SYNTHÈSE PAR PRODUIT")
    print("-" * 70)
    print(f"{'Produit':<22} {'Actif':>16} {'Passif':>16} {'Contrats':>10}")
    print("-" * 70)
    produits = sorted({r["produit"] for r in rows})
    for p in produits:
        a = sum(r["montant_bilan"] for r in rows if r["produit"] == p and r["categorie"] == "asset")
        l = sum(r["montant_bilan"] for r in rows if r["produit"] == p and r["categorie"] == "liability")
        c = sum(r["contrats"] for r in rows if r["produit"] == p)
        print(f"{p:<22} {bn(a):>16} {bn(l):>16} {c:>10,}")

    print()
    print("HORS BILAN — Dérivés (informatif)")
    print("-" * 70)
    print(f"{'Produit':<22} {'Type contrat':<22} {'Contrats':>10} {'Notionnel':>18}")
    print("-" * 70)
    for d in deriv:
        print(f"{d['produit']:<22} {d['contract_type']:<22} {d['contrats']:>10,} {bn(d['montant']):>18}")
    print("-" * 70)
    print(f"{'Total dérivés':<54} {sum(d['contrats'] for d in deriv):>10,}")

    out = {
        "context_id": CONTEXT_ID,
        "reporting_date": "2024-06-30",
        "total_actif_eur": total_actif,
        "total_passif_eur": total_passif,
        "ecart_eur": ecart,
        "lignes_bilan": rows,
        "derives": deriv,
    }
    out_path = Path(__file__).parent / "data" / "bilan_par_produit.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nExport JSON : {out_path}")


if __name__ == "__main__":
    main()
