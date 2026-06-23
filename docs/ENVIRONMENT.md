# Environnement Oracle — CDC Demo

## Contexte cible

| Paramètre | Valeur |
|-----------|--------|
| **Context ID** | `92382` |
| **Book** | `MM_DB1` |
| **Reporting date** | `2024-06-30` |
| **Partition paramètres** | `S00000000141` |
| **Partition données** | `S00000000142` |
| **Contexte référence COA (Cortex)** | `92375` |

## Connexion

Les scripts Python utilisent `python-oracledb` et ouvrent le contexte via :

```sql
PACK_CONTEXT.CONTEXTID_OPEN(:context_id)
```

### Fichier de configuration

Par défaut, les scripts pointent vers :

`C:\Tools\rfo-mcp-0.6\config.json`

Pour un autre poste, copiez `config/oracle.json.example` vers cet emplacement (ou adaptez `CONFIG_PATH` dans chaque script).

```powershell
mkdir C:\Tools\rfo-mcp-0.6 -Force
copy config\oracle.json.example C:\Tools\rfo-mcp-0.6\config.json
# puis éditez les identifiants Oracle
```

## Périmètre des contrats

- Préfixe des références générées : `CDC_%`
- `IMPORT_SOURCE` principal : `DB_IMPORT`
- Certains produits historiques : `OST_48`, `SWAP_48`, `Titres_48`

## Configuration métier chargée en base

| Objet | Code / nom | Notes |
|-------|------------|-------|
| Chart of accounts set | `CDC_SET` | `account_set_id` existant réutilisé (`8657457196564302`) |
| Time bucket | `CDC_TB` | `GENER_TIME_BUCKET` cloné depuis `CASA_TB` |
| Time bucket header | `TIME_BUCKET.CODE = 'CDC_TB'` | `band_desc_interval`, `ADJUST=1` |

## Conventions de signe

| Table | Passif | Actif |
|-------|--------|-------|
| **LOANDEPO** | `NOMINAL` < 0, `OUTSTANDING` < 0 | `NOMINAL` > 0, `OUTSTANDING` > 0 |
| **ACCOUNT** | `BALANCE` < 0 (`DEPOSIGHTAUT`, `MKTFACCTLORO`) | `BALANCE` > 0 (`LOANOVERDRAF`) |

Types LOANDEPO :

- Passifs : `DEPOPLANSPEL`, `MKTFBORROAUT`
- Actifs : `LOANTRADFINA`

## Bilan cible

| Métrique | Valeur |
|----------|--------|
| Contrats | 140 000 |
| Actifs | ~170 Md€ |
| Passifs | ~170 Md€ |

Détail : `data/population_summary.json`
