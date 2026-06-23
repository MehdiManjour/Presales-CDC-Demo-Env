# Presales CDC Demo Environment

Environnement de démonstration **presales** pour un portefeuille bancaire équilibré (~**140 000** contrats, bilan **~170 Md€** actif/passif) sur Oracle RFO / Cortex.

| Paramètre | Valeur |
|-----------|--------|
| Contexte Oracle | **92382** |
| Book | **MM_DB1** |
| Reporting date | **2024-06-30** |
| Préfixe contrats | **CDC_** |
| COA set | **CDC_SET** |
| Time bucket | **CDC_TB** |

## Contenu du dépôt

Ce repository regroupe **l'intégralité** du travail réalisé : scripts Python, jeux de données CSV/XML, propositions COA, documentation et runbook de reconstruction.

```
Presales-CDC-Demo-Env/
├── README.md                 # Ce fichier
├── requirements.txt          # python-oracledb, openpyxl
├── config/
│   └── oracle.json.example   # Modèle connexion (sans secrets)
├── docs/
│   ├── ENVIRONMENT.md        # Contexte Oracle, partitions, conventions
│   ├── RUNBOOK.md            # Pipeline pas-à-pas
│   └── SCRIPTS.md            # Catalogue des 116 scripts
├── data/                     # Données générées (~80+ Mo)
│   ├── *.csv / *.xml         # 9 tables produit
│   ├── coa_mapping/          # CDC_SET + 140k mappings
│   ├── gl_mapping/           # Travail GL initial (référence)
│   └── population_summary.json
├── import-errors/            # Notes erreurs import
└── *.py                      # Scripts à la racine
```

**~170 fichiers** — dont **116 scripts Python** et **~70 Mo** de données CSV.

## Démarrage rapide

```powershell
# 1. Cloner le repo
git clone https://github.com/VOTRE_ORG/Presales-CDC-Demo-Env.git
cd Presales-CDC-Demo-Env

# 2. Python
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 3. Connexion Oracle (adapter les identifiants)
mkdir C:\Tools\rfo-mcp-0.6 -Force
copy config\oracle.json.example C:\Tools\rfo-mcp-0.6\config.json

# 4. Ouvrir le contexte et contrôler l'état
python probe_db_state_92382.py
python check_balance_sheet.py
```

## Pipeline principal

Voir le détail complet dans [docs/RUNBOOK.md](docs/RUNBOOK.md).

| Phase | Scripts clés |
|-------|----------------|
| Gabarits | `generate_templates.py` |
| Génération 140k | `populate_contracts.py` |
| Chargement trésorerie | `load_loandepo_account.py` |
| Signes actif/passif | `update_loandepo_account_signs.py` |
| Dérivés / FOREX | `update_forex_full.py`, `update_options_full.py`, `update_future_full.py` |
| Index → equity | `migrate_index_to_equity.py` |
| COA CDC_SET | `propose_cdc_coa_set.py` → `load_cdc_set_to_db.py` |
| Time bucket | `load_cdc_gener_time_bucket.py` |

## Données générées

| Table | Lignes | Rôle |
|-------|-------:|------|
| SECURITY | 13 700 | Obligations, actions, fonds, sous-jacents |
| SECURITY_POSITIONS | 13 500 | Positions titres |
| LOANDEPO | 46 000 | Dépôts / prêts / emprunts (maturés) |
| ACCOUNT | 61 000 | Dépôts / découverts / LORO (vivants) |
| REPO | 5 000 | Repos sur obligations |
| OPTIONS | 1 000 | Options sur actions |
| SWAP | 8 000 | IRS et dérivés taux |
| FUTURE | 3 000 | Futures sur actions |
| FOREX | 2 500 | Forward FX |

CSV : UTF-8 BOM, séparateur `;`. XML : échantillon 50 lignes pour tests d'import.

## Configuration COA

Approche retenue (modèle **Cortex**) :

- `ACCOUNT_SET` / `ACCOUNT_SET_ITEM` — jeu **CDC_SET** (15 nœuds)
- `ACCOUNT_CONTRACT_DEF` — règles globales + 6 règles CDC
- `ACCOUNT_CONTRACT` — **140 200** mappings explicites

Fichiers : `data/coa_mapping/cdc_set_proposal.json`, `cdc_account_contract_all.csv`, `CDC_SET_configuration_load_v4.xlsx`

## Publication GitHub

```powershell
cd C:\Users\MehdiManjour\Presales-CDC-Demo-Env
git init
git add .
git commit -m "Initial import: CDC demo env scripts and data for context 92382"
git branch -M main
git remote add origin https://github.com/VOTRE_ORG/Presales-CDC-Demo-Env.git
git push -u origin main
```

> **Ne jamais committer** `config/oracle.json` ni de mots de passe — le fichier est listé dans `.gitignore`.

## Documentation

- [Environnement Oracle](docs/ENVIRONMENT.md)
- [Runbook reconstruction](docs/RUNBOOK.md)
- [Catalogue scripts](docs/SCRIPTS.md)

## Origine

Projet développé interactivement pour le contexte CDC **92382**. Copie consolidée depuis `cdc-contract-db` vers ce dépôt **Presales-CDC-Demo-Env**.
