# Catalogue des scripts

116 scripts Python à la racine du dépôt. Convention de nommage :

| Préfixe | Rôle |
|---------|------|
| *(aucun)* / `generate_*`, `populate_*`, `propose_*`, `export_*`, `analyze_*`, `bilan_*` | Génération de données et livrables |
| `load_*`, `regenerate_*` | Chargement / régénération en base ou fichiers |
| `update_*`, `migrate_*`, `refresh_*` | Corrections et migrations |
| `verify_*`, `check_*` | Contrôles et validations |
| `probe_*` | Diagnostic Oracle (lecture seule) |
| `debug_*`, `test_*`, `find_*`, `dump_*`, `q_*` | Investigation / tests ponctuels |

---

## Scripts principaux (pipeline)

| Script | Description |
|--------|-------------|
| `generate_templates.py` | Gabarits CSV/XML + métadonnées colonnes/contraintes depuis Oracle |
| `populate_contracts.py` | Génère le portefeuille 140k contrats, bilan 170 Md€ |
| `load_loandepo_account.py` | Charge LOANDEPO et ACCOUNT en base |
| `load_forex.py` | Charge les contrats FOREX |
| `update_loandepo_account_signs.py` | Signes `NOMINAL`/`OUTSTANDING` (LOANDEPO) et `BALANCE` (ACCOUNT) |
| `update_loandepo_maturity.py` | Corrige les dates de maturité LOANDEPO |
| `update_forex_full.py` | Complète / corrige FOREX (`DELIVERY_DATE`, courbes, etc.) |
| `update_options_full.py` | Complète les champs OPTIONS |
| `update_options_nominal.py` | Ajuste `nominal_position` options |
| `update_future_full.py` | Complète FUTURE (sous-jacent, prix, devise) |
| `update_account_rates.py` | Taux ACCOUNT flottants/fixes |
| `update_security_fund_nav.py` | NAV fonds (`CHK_SECURITY_165`) |
| `update_security_fund_total.py` | Champ `TOTAL` fonds |
| `update_security_fund_accrual.py` | `accrual_basis` fonds famille F |
| `update_security_check_errors.py` | Recalcul erreurs SECURITY |
| `migrate_index_to_equity.py` | Migration SECURITY `I→E`, OPTIONS/FUTURE `J→E` |
| `verify_index_migration.py` | Vérifie post-migration index/equity |
| `propose_cdc_coa_set.py` | Proposition `CDC_SET` (JSON + CSV mapping) |
| `export_cdc_coa_excel.py` | Export Excel configuration COA |
| `load_cdc_set_to_db.py` | Charge `ACCOUNT_SET`, items, defs, `ACCOUNT_CONTRACT` |
| `load_cdc_gener_time_bucket.py` | Clone `GENER_TIME_BUCKET` CASA_TB → CDC_TB |
| `check_balance_sheet.py` | Contrôle bilan actif/passif ~170 Md€ |
| `bilan_par_produit.py` | Bilan ventilé par produit |
| `analyze_gl_mapping.py` | Analyse initiale mapping GL (historique) |
| `propose_gl_mapping.py` | Proposition plan comptable (approche abandonnée au profit COA set) |

---

## Vérifications

| Script | Description |
|--------|-------------|
| `verify_forex_constraints.py` | Contraintes FOREX |
| `verify_options_constraints.py` | Contraintes OPTIONS |
| `verify_account_rates.py` | Cohérence taux ACCOUNT |
| `check_load_prereqs.py` | Prérequis avant chargement |
| `check_load_prereqs2.py` | Prérequis (variante) |
| `check_import_source.py` | Cohérence `IMPORT_SOURCE` |

---

## Régénération partielle

| Script | Description |
|--------|-------------|
| `regenerate_forex.py` | Régénère fichiers FOREX |
| `regenerate_loandepo_account.py` | Régénère LOANDEPO/ACCOUNT |
| `refresh_options_status.py` | Rafraîchit statuts OPTIONS |
| `dump_templates.py` | Dump templates intermédiaires |

---

## Scripts probe (diagnostic)

<details>
<summary>Liste complète (cliquer pour déplier)</summary>

- `probe_account.py` — colonnes ACCOUNT
- `probe_account_rates.py` / `probe_account_rates2.py` — taux
- `probe_account_required.py` — champs obligatoires ACCOUNT
- `probe_account_set.py` — ACCOUNT_SET / CONTRACT_DEF
- `probe_accrual_by_family.py` — accrual par famille SECURITY
- `probe_cdc_coa_fields.py` — champs COA CDC
- `probe_cdc_set.py` — état CDC_SET
- `probe_coa_all_index.py` / `probe_coa_all_nodes.py` — nœuds COA
- `probe_coa_nodes.py` / `probe_coa_nodes2.py`
- `probe_cols.py` — colonnes métadonnées
- `probe_counts.py` — décomptes tables
- `probe_cortex_coa.py` / `probe_cortex_full.py` — référence Cortex 92375
- `probe_curves.py` / `probe_curve_fk.py` — courbes FX
- `probe_db_state_92382.py` — état global contexte
- `probe_entity_check.py` — contrôles entité
- `probe_exchange.py` — devises / change
- `probe_families.py` — familles SECURITY
- `probe_floating_pattern.py` — motifs taux flottants
- `probe_forex_curves.py` / `probe_forex_db.py` / `probe_forex_errors.py` / `probe_forex_status.py`
- `probe_fund_constraints.py` / `probe_fund_other_constraints.py` / `probe_fund_total_ref.py`
- `probe_future_full.py` / `probe_future_ref.py`
- `probe_gener_time_bucket.py` — TIME_BUCKET / GENER_TIME_BUCKET
- `probe_gl_attr9.py` / `probe_gl_keys.py` / `probe_gl_mapping.py` / `probe_gl_mapping2.py` / `probe_gl_tables.py`
- `probe_index_coa.py` … `probe_index_coa4.py` — mapping index COA
- `probe_index_migration_pre.py` / `probe_index_to_equity.py`
- `probe_loandepo_maturity.py` / `probe_loandepo_signs.py`
- `probe_meta.py` — TABLE_COLUMNS
- `probe_options_errors2.py` / `probe_options_fields.py` / `probe_options_full.py`
- `probe_options_nominal.py` / `probe_options_ref.py` / `probe_options_ref2.py`
- `probe_options_status.py` / `probe_options_status2.py`
- `probe_other_contexts.py`
- `probe_populate.py` — templates populate
- `probe_rates_by_type.py`
- `probe_recheck_procs.py`
- `probe_refs2.py`
- `probe_row_status.py`
- `probe_security_check_errors.py` / `probe_security_coa.py`
- `probe_security_f_constraint.py` / `probe_security_funds.py` / `probe_security_nav.py`
- `probe_tenor.py`

</details>

---

## Debug / test / utilitaires

| Script | Description |
|--------|-------------|
| `debug_load.py` / `debug_load2.py` / `debug_load3.py` | Debug chargements |
| `debug_partition.py` | Debug partitions Oracle |
| `test_future_update.py` / `test_options_update.py` / `test_status_touch.py` | Tests unitaires ponctuels |
| `find_app_dir.py` / `find_app_dir2.py` | Localisation répertoire application RFO |
| `find_import_tables.py` | Tables d'import |
| `q_log_tables.py` | Requête tables log |

---

## Données associées

| Répertoire / fichier | Contenu |
|----------------------|---------|
| `data/*.csv` | Jeux complets par table (~140k lignes au total) |
| `data/*.xml` | Échantillons import (50 lignes / table) |
| `data/*_metadata.json` | Schéma colonnes + contraintes |
| `data/population_summary.json` | Synthèse portefeuille |
| `data/manifest.json` | Index des gabarits |
| `data/coa_mapping/` | Proposition COA CDC + exports Cortex |
| `data/gl_mapping/` | Travail initial GL (référence historique) |
| `data/forex_*` / `data/loandepo_account_manifest.json` | Manifests de chargement |
| `import-errors/README.md` | Notes sur erreurs d'import |
