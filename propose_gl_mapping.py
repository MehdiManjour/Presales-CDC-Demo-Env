"""Build CDC chart of accounts mapping proposal from 92375 patterns."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
OUT = Path(r"C:\Users\MehdiManjour\cdc-contract-db\data\gl_mapping")

# CDC product -> reference ATTRIBUTE_9 from 92375 (plan comptable key)
CDC_TO_ATTR9 = {
    ("LOANDEPO", "DEPOPLANSPEL", "L"): ("P5281100", "P5281100", "Dépôts à terme / plans épargne"),
    ("LOANDEPO", "LOANTRADFINA", "A"): ("A5231100", "A5231100", "Crédits financement commercial"),
    ("LOANDEPO", "MKTFBORROAUT", "L"): ("P5131000", "P5131000", "Emprunts marché / groupe"),
    ("ACCOUNT", "DEPOSIGHTAUT", "L"): ("P5211000", "P5211000", "Dépôts à vue"),
    ("ACCOUNT", "LOANOVERDRAF", "A"): ("A5231100", "A5231100", "Découverts / crédits"),
    ("ACCOUNT", "MKTFACCTLORO", "L"): ("P5131000", "P5131000", "Emprunts Loro / marché"),
    ("SECURITY_POSITIONS", "B", "L"): ("A6311000", "A6311000", "Obligations détenues"),
    ("SECURITY_POSITIONS", "B", "S"): ("P6321000", "P6321000", "Obligations émises (passif)"),
    ("SECURITY_POSITIONS", "E", "L"): ("A6321000", "A6321000", "Actions / participations"),
    ("SECURITY_POSITIONS", "F", "L"): ("A1311000", "A1311000", "Parts de fonds"),
    ("REPO", "R", None): ("P9411000", "P9411000", "Repos / pensions livrées"),
    ("SWAP", "IRS", None): ("A5100100", "A5100100", "Swaps taux (actif hors bilan)"),
    ("OPTIONS", "OPTION", None): ("A5100100", "A5100100", "Options (hors bilan)"),
    ("FUTURE", "FUTURE", None): ("A5100100", "A5100100", "Futures (hors bilan)"),
    ("FOREX", "DERIFXFORWRD", None): ("A5100100", "A5100100", "Change à terme"),
}


def connect():
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    o = cfg["oracle"]
    return oracledb.connect(
        user=o["username"], password=o["password"],
        host=o["host"], port=o["port"], service_name=o["service_name"],
    )


def mapping_for_attr9(cur, input_table: str, attr9: str) -> list[dict]:
    cur.execute(
        """
        SELECT dimension_1, gl_account_code, gl_amount_type, gaap_code
        FROM gl_rec_mapping
        WHERE input_table = :t AND dimension_1 = :d
        ORDER BY gl_amount_type, gl_account_code
        """,
        {"t": input_table, "d": attr9},
    )
    return [
        {
            "dimension_1_attribute_9": r[0],
            "gl_account_code": r[1],
            "gl_amount_type": r[2],
            "gaap_code": r[3],
        }
        for r in cur.fetchall()
    ]


def account_desc(cur, code: str) -> str | None:
    cur.execute(
        "SELECT account_desc, account_type FROM gl_account WHERE account_code = :c",
        {"c": code},
    )
    row = cur.fetchone()
    return f"{row[0]} ({row[1]})" if row else None


def cdc_volumes(cur) -> list[dict]:
    rows = []
    cur.execute(
        """
        SELECT 'LOANDEPO' AS produit, contract_type, attribute_9,
               CASE WHEN nominal < 0 THEN 'Passif' ELSE 'Actif' END,
               COUNT(*), ROUND(SUM(ABS(nominal)),2)
        FROM loandepo WHERE contract_reference LIKE 'CDC_%'
        GROUP BY contract_type, attribute_9,
                 CASE WHEN nominal < 0 THEN 'Passif' ELSE 'Actif' END
        """
    )
    for r in cur.fetchall():
        rows.append(dict(zip(
            ["produit", "contract_type", "attribute_9_actuel", "bilan", "contrats", "montant_eur"], r
        )))
    cur.execute(
        """
        SELECT 'ACCOUNT', account_type, attribute_9,
               CASE WHEN balance < 0 THEN 'Passif' ELSE 'Actif' END,
               COUNT(*), ROUND(SUM(ABS(balance)),2)
        FROM account WHERE account_reference LIKE 'CDC_%'
        GROUP BY account_type, attribute_9,
                 CASE WHEN balance < 0 THEN 'Passif' ELSE 'Actif' END
        """
    )
    for r in cur.fetchall():
        rows.append(dict(zip(
            ["produit", "contract_type", "attribute_9_actuel", "bilan", "contrats", "montant_eur"], r
        )))
    cur.execute(
        """
        SELECT 'SECURITY_POSITIONS', s.security_family || '/' || sp.long_short,
               sp.attribute_9,
               CASE sp.long_short WHEN 'L' THEN 'Actif' ELSE 'Passif' END,
               COUNT(*), ROUND(SUM(sp.nominal),2)
        FROM security_positions sp
        JOIN security s ON s.security_reference = sp.security_reference
        WHERE sp.contract_reference LIKE 'CDC_%'
        GROUP BY s.security_family, sp.long_short, sp.attribute_9
        """
    )
    for r in cur.fetchall():
        rows.append(dict(zip(
            ["produit", "contract_type", "attribute_9_actuel", "bilan", "contrats", "montant_eur"], r
        )))
    cur.execute(
        """
        SELECT 'REPO', repo_type, attribute_9, 'Passif', COUNT(*), ROUND(SUM(cash_nominal),2)
        FROM repo WHERE contract_reference LIKE 'CDC_%'
        GROUP BY repo_type, attribute_9
        """
    )
    for r in cur.fetchall():
        rows.append(dict(zip(
            ["produit", "contract_type", "attribute_9_actuel", "bilan", "contrats", "montant_eur"], r
        )))
    for table, type_col in [
        ("SWAP", "swap_type"),
        ("OPTIONS", "contract_type"),
        ("FUTURE", "contract_type"),
        ("FOREX", "contract_type"),
    ]:
        cur.execute(
            f"""
            SELECT '{table}', {type_col}, attribute_9, 'Hors bilan', COUNT(*), 0
            FROM {table} WHERE contract_reference LIKE 'CDC_%'
            GROUP BY {type_col}, attribute_9
            """
        )
        for r in cur.fetchall():
            rows.append(dict(zip(
                ["produit", "contract_type", "attribute_9_actuel", "bilan", "contrats", "montant_eur"], r
            )))
    return rows


def lookup_key(row: dict) -> tuple | None:
    p = row["produit"]
    ct = row["contract_type"]
    side = "L" if row["bilan"] == "Passif" else "A" if row["bilan"] == "Actif" else None
    if p == "LOANDEPO":
        return (p, ct, side)
    if p == "ACCOUNT":
        return (p, ct, side)
    if p == "SECURITY_POSITIONS":
        fam, ls = ct.split("/")
        return (p, fam, ls)
    if p == "REPO":
        return (p, ct, None)
    return (p, ct, None)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92375])

    volumes = []
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92382])
    volumes = cdc_volumes(cur)
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [92375])

    proposal = []
    for vol in volumes:
        key = lookup_key(vol)
        ref = CDC_TO_ATTR9.get(key) if key else None
        attr9_prop, gl_principal, libelle = ref if ref else (None, None, "A définir")
        mappings = mapping_for_attr9(cur, vol["produit"], attr9_prop) if attr9_prop else []
        # Also check current attr9 mapping
        current_mappings = (
            mapping_for_attr9(cur, vol["produit"], vol["attribute_9_actuel"])
            if vol.get("attribute_9_actuel")
            else []
        )
        proposal.append(
            {
                **vol,
                "attribute_9_propose": attr9_prop,
                "libelle_propose": libelle,
                "mapping_92375_propose": mappings,
                "mapping_92375_actuel": current_mappings,
                "action_contrat": (
                    f"Mettre ATTRIBUTE_9 = {attr9_prop}"
                    if attr9_prop and attr9_prop != vol.get("attribute_9_actuel")
                    else "OK" if mappings or current_mappings else "Créer mapping"
                ),
            }
        )

    # Summary structure 92375
    cur.execute(
        """
        SELECT input_table, COUNT(DISTINCT dimension_1), COUNT(*)
        FROM gl_rec_mapping GROUP BY input_table ORDER BY input_table
        """
    )
    ref_summary = [{"input_table": r[0], "distinct_attr9": r[1], "mapping_rows": r[2]} for r in cur.fetchall()]

    out = {
        "reference_context": 92375,
        "cdc_context": 92382,
        "mapping_table": "GL_REC_MAPPING",
        "dimension_1_field": "ATTRIBUTE_9",
        "reco_set": {"id": 262, "code": "CASA Reco Param"},
        "reference_summary": ref_summary,
        "proposal": proposal,
    }
    path = OUT / "cdc_plan_comptable_proposal.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    csv_path = OUT / "cdc_plan_comptable_proposal.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow([
            "Produit", "Type_contrat", "Bilan", "Contrats", "Montant_EUR",
            "ATTRIBUTE_9_actuel", "ATTRIBUTE_9_propose", "Libelle",
            "Compte_GL_principal", "Type_montant", "Comptes_GL_mapping_92375", "Action",
        ])
        for p in proposal:
            if p["mapping_92375_propose"]:
                for m in p["mapping_92375_propose"]:
                    w.writerow([
                        p["produit"], p["contract_type"], p["bilan"], p["contrats"], p["montant_eur"],
                        p.get("attribute_9_actuel"), p.get("attribute_9_propose"), p.get("libelle_propose"),
                        m["gl_account_code"], m["gl_amount_type"],
                        len(p["mapping_92375_propose"]), p.get("action_contrat"),
                    ])
            else:
                w.writerow([
                    p["produit"], p["contract_type"], p["bilan"], p["contrats"], p["montant_eur"],
                    p.get("attribute_9_actuel"), p.get("attribute_9_propose"), p.get("libelle_propose"),
                    "", "", 0, p.get("action_contrat"),
                ])

    print(json.dumps(ref_summary, indent=2))
    print(f"\nExported: {path}\n         {csv_path}")
    for p in proposal:
        maps = p["mapping_92375_propose"]
        codes = ", ".join(f"{m['gl_account_code']}({m['gl_amount_type']})" for m in maps[:3])
        print(
            f"{p['produit']:20} {p['contract_type']:15} {p['bilan']:8} "
            f"{p.get('attribute_9_actuel')} -> {p.get('attribute_9_propose')} | {codes or 'NO MAP'}"
        )
    conn.close()


if __name__ == "__main__":
    main()
