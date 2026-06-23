# Runbook — reconstruction de l'environnement CDC Demo

Ce document résume **dans l'ordre logique** tout ce qui a été réalisé sur le contexte **92382**.

## 1. Prérequis

1. Book `MM_DB1` présent dans `DEAL_BOOK`
2. Contexte Oracle **92382** accessible
3. Python 3.12+ et dépendances : `pip install -r requirements.txt`
4. Fichier Oracle configuré (voir [ENVIRONMENT.md](ENVIRONMENT.md))

## 2. Génération des gabarits d'import

Extraction des métadonnées (`TABLE_COLUMNS`, `TABLE_CONSTRAINTS`) et d'échantillons depuis la base :

```powershell
python generate_templates.py
```

**Sortie** : `data/*.csv`, `data/*.xml`, `data/*_metadata.json`, `data/manifest.json`

Tables : `SECURITY`, `SECURITY_POSITIONS`, `LOANDEPO`, `ACCOUNT`, `REPO`, `OPTIONS`, `SWAP`, `FUTURE`, `FOREX`.

## 3. Génération du portefeuille 140k / 170 Md€

```powershell
python populate_contracts.py
```

**Sortie** : fichiers CSV complets dans `data/` + `data/population_summary.json`

Mix produits : dépôts, prêts, emprunts, obligations, actions, OPCVM, repos, options, swaps, futures, forex.

## 4. Chargements et corrections par produit

| Étape | Script | Objet |
|-------|--------|-------|
| LOANDEPO / ACCOUNT | `load_loandepo_account.py` | Chargement masse trésorerie |
| Échéances LOANDEPO | `update_loandepo_maturity.py` | Dates de maturité |
| Signes LOANDEPO / ACCOUNT | `update_loandepo_account_signs.py` | `NOMINAL`/`OUTSTANDING`/`BALANCE` |
| FOREX | `load_forex.py`, `update_forex_full.py` | 2 500 contrats, `DELIVERY_DATE` |
| OPTIONS | `update_options_full.py`, `update_options_nominal.py` | Contraintes + nominal equity |
| FUTURE | `update_future_full.py` | Sous-jacents + prix |
| SECURITY fonds | `update_security_fund_nav.py`, `update_security_fund_total.py`, `update_security_fund_accrual.py` | NAV / contraintes fonds |
| Taux ACCOUNT | `update_account_rates.py` | Taux flottants / fixes |

Vérifications associées : `verify_forex_constraints.py`, `verify_options_constraints.py`, `verify_account_rates.py`, `check_balance_sheet.py`, `bilan_par_produit.py`.

## 5. Migration index → equity

Les sous-jacents `CDC_IDX_*` et dérivés sont passés de famille **I/J** à **E** :

```powershell
python migrate_index_to_equity.py
python verify_index_migration.py
```

- 200 `SECURITY` : `I` → `E` (`SEC_DET_I` → `SEC_DET_E`)
- 1 000 `OPTIONS` : `underlying_family` `J` → `E`
- 3 000 `FUTURE` : idem
- Recalcul `nominal_position` options sur actions

## 6. Configuration COA (`CDC_SET`)

### Génération des propositions

```powershell
python propose_cdc_coa_set.py
python export_cdc_coa_excel.py
```

**Sortie** :

- `data/coa_mapping/cdc_set_proposal.json`
- `data/coa_mapping/cdc_account_contract_all.csv` (140 200 lignes)
- Excel multi-feuilles (régénérable via `export_cdc_coa_excel.py`)

Architecture retenue : `ACCOUNT_SET` + `ACCOUNT_SET_ITEM` + `ACCOUNT_CONTRACT_DEF` + `ACCOUNT_CONTRACT` (modèle Cortex, nœuds explicites).

### Chargement en base

```powershell
python load_cdc_set_to_db.py
```

- 15 nœuds COA (`ACTIONS`, `OPCVM`, `AUTRES DERIVES`, `LORI INTERBANCAIRES-P`, …)
- 6 règles `ACCOUNT_CONTRACT_DEF` spécifiques CDC
- 140 200 lignes `ACCOUNT_CONTRACT` (périmètre `CDC_%` uniquement)

## 7. Time bucket `CDC_TB`

```powershell
python load_cdc_gener_time_bucket.py
```

Clone les 10 bandes `GENER_TIME_BUCKET` de `CASA_TB` vers `TB_TYPE = 'CDC_TB'`.

## 8. Contrôles finaux recommandés

```powershell
python check_balance_sheet.py
python bilan_par_produit.py
python probe_db_state_92382.py
python probe_gener_time_bucket.py
python probe_loandepo_signs.py
```

## 9. Ordre d'import des fichiers CSV (si rechargement from scratch)

```
SECURITY → SECURITY_POSITIONS → LOANDEPO / ACCOUNT → REPO → OPTIONS → SWAP / FUTURE / FOREX
```

Puis exécuter les scripts de correction et de configuration (sections 4 à 7).

## Scripts de diagnostic

Les fichiers `probe_*.py`, `debug_*.py` et `test_*.py` ont servi à l'investigation Oracle (contraintes, FK, statuts). Ils sont conservés pour le support presales — voir [SCRIPTS.md](SCRIPTS.md).
