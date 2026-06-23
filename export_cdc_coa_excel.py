"""Export CDC_SET configuration tables to a multi-sheet Excel workbook."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import oracledb
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
BASE = Path(__file__).resolve().parent / "data" / "coa_mapping"
PROPOSAL = BASE / "cdc_set_proposal.json"
OUT_XLSX = BASE / "CDC_SET_configuration_load_v4.xlsx"
CDC_CONTEXT = 92382
DATA_PARTITION = "S00000000142"
PARAM_PARTITION = "S00000000141"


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


def autosize_columns(ws, max_width: int = 80):
    for col_idx, column_cells in enumerate(ws.columns, start=1):
        length = 0
        for cell in column_cells:
            if cell.value is not None:
                length = max(length, len(str(cell.value)))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_width, length + 2)


def write_sheet(ws, headers: list[str], rows: list[list]):
    bold = Font(bold=True)
    ws.append(headers)
    for cell in ws[1]:
        cell.font = bold
    for row in rows:
        ws.append(row)


def fetch_account_contract_rows() -> list[list]:
    proposal = json.loads(PROPOSAL.read_text(encoding="utf-8"))
    pk = proposal["account_set"]["partition_key"]
    pk_data = DATA_PARTITION

    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CDC_CONTEXT])

    import_by_ref: dict[tuple[str, str], str] = {}

    def load_refs(table: str, ref_col: str):
        cur.execute(
            f"""
            SELECT {ref_col}, import_source
            FROM {table}
            WHERE partition_key = :pk AND {ref_col} LIKE 'CDC_%'
            """,
            {"pk": DATA_PARTITION},
        )
        for ref, src in cur.fetchall():
            import_by_ref[(table, ref)] = src

    load_refs("account", "account_reference")
    load_refs("loandepo", "contract_reference")
    load_refs("security_positions", "contract_reference")
    load_refs("repo", "contract_reference")
    load_refs("swap", "contract_reference")
    load_refs("forex", "contract_reference")
    load_refs("options", "contract_reference")
    load_refs("future", "contract_reference")
    load_refs("security", "security_reference")
    conn.close()

    rows: list[list] = []
    csv_path = BASE / "cdc_account_contract_all.csv"
    with csv_path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for item in reader:
            table_name = item["table_name"]
            contract_ref = item["contract_ref"]
            if table_name == "ACCOUNT":
                src = import_by_ref.get((table_name, contract_ref), item["import_source"])
            else:
                src = import_by_ref.get((table_name, contract_ref), item["import_source"])
            rows.append(
                [
                    pk,
                    table_name,
                    contract_ref,
                    pk_data,
                    item["coa_account_name"],
                    src,
                ]
            )
    return rows


def main():
    proposal = json.loads(PROPOSAL.read_text(encoding="utf-8"))
    account_set = proposal["account_set"]
    pk = account_set["partition_key"]

    wb = Workbook()
    ws_readme = wb.active
    ws_readme.title = "README"
    readme_lines = [
        "CDC_SET manual load workbook",
        "",
        "Context: 92382 | Param partition: S00000000141 | Data partition: S00000000142",
        "",
        "Load order:",
        "1. ACCOUNT_SET (1 row)",
        "2. ACCOUNT_SET_ITEM (16 rows)",
        "3. ACCOUNT_CONTRACT_DEF_LOAD (6 new SQL rules to INSERT)",
        "4. ACCOUNT_CONTRACT (140,200 rows: 140k contrats + 200 titres indices)",
        "",
        "Sheet INDEX_MAPPING: resume des produits indices.",
        "Sheets ACCOUNT_CONTRACT_DEF_REF and MAPPING_SUMMARY are reference only.",
        "Reused Cortex SQL rules should already exist on the param partition.",
        "Only insert rows from ACCOUNT_CONTRACT_DEF_LOAD unless a rule is missing.",
    ]
    for line in readme_lines:
        ws_readme.append([line])

    ws_set = wb.create_sheet("ACCOUNT_SET")
    write_sheet(
        ws_set,
        ["PARTITION_KEY", "ACCOUNT_SET_ID", "ACCOUNT_SET_NAME", "DESCRIPTION"],
        [
            [
                account_set["partition_key"],
                account_set["account_set_id"],
                account_set["account_set_name"],
                account_set["description"],
            ]
        ],
    )
    autosize_columns(ws_set)

    ws_items = wb.create_sheet("ACCOUNT_SET_ITEM")
    item_rows = [
        [item["partition_key"], item["account_set_id"], item["coa_node_name"]]
        for item in proposal["account_set_items"]
    ]
    write_sheet(
        ws_items,
        ["PARTITION_KEY", "ACCOUNT_SET_ID", "COA_NODE_NAME"],
        item_rows,
    )
    autosize_columns(ws_items)

    ws_def_load = wb.create_sheet("ACCOUNT_CONTRACT_DEF_LOAD")
    def_load_rows = []
    for rule in proposal["account_contract_def"]["new_cdc_rules"]:
        def_load_rows.append(
            [
                pk,
                rule["coa_account_name"],
                rule["run_order"],
                rule["sql_expression"],
                "T",
                rule.get("cdc_products", ""),
                rule.get("reason", ""),
            ]
        )
    write_sheet(
        ws_def_load,
        [
            "PARTITION_KEY",
            "COA_ACCOUNT_NAME",
            "RUN_ORDER",
            "SQL_EXPRESSION",
            "IS_VALID",
            "CDC_PRODUCTS",
            "REASON",
        ],
        def_load_rows,
    )
    autosize_columns(ws_def_load, max_width=120)

    ws_def_ref = wb.create_sheet("ACCOUNT_CONTRACT_DEF_REF")
    def_ref_rows = []
    for rule in proposal["account_contract_def"]["reused_from_cortex"]:
        action = "VERIFY_EXISTS"
        note = rule.get("note", "Already defined in Cortex param partition")
        if rule["coa_account_name"] == "TITRES SENIORS":
            action = "VERIFY_OR_UPDATE"
            note = (
                "CDC proposal adds long_short='L'. "
                "Update existing Cortex SQL or add a CDC-specific variant."
            )
        def_ref_rows.append(
            [
                pk,
                rule["coa_account_name"],
                rule["run_order"],
                rule["sql_expression"],
                "T",
                action,
                rule.get("cdc_products", ""),
                note,
            ]
        )
    write_sheet(
        ws_def_ref,
        [
            "PARTITION_KEY",
            "COA_ACCOUNT_NAME",
            "RUN_ORDER",
            "SQL_EXPRESSION",
            "IS_VALID",
            "LOAD_ACTION",
            "CDC_PRODUCTS",
            "NOTE",
        ],
        def_ref_rows,
    )
    autosize_columns(ws_def_ref, max_width=120)

    print("Fetching ACCOUNT_CONTRACT rows with import_source from Oracle...")
    contract_rows = fetch_account_contract_rows()
    ws_contract = wb.create_sheet("ACCOUNT_CONTRACT")
    write_sheet(
        ws_contract,
        [
            "PARTITION_KEY",
            "TABLE_NAME",
            "CONTRACT_REF",
            "PARTITION_KEY_DATA",
            "COA_ACCOUNT_NAME",
            "IMPORT_SOURCE",
        ],
        contract_rows,
    )
    # Skip autosize on 140k rows for performance

    ws_summary = wb.create_sheet("MAPPING_SUMMARY")
    summary_rows = [
        [
            item["table_name"],
            item["coa_account_name"],
            item["count"],
        ]
        for item in proposal["account_contract_summary"]["by_table_and_coa"]
    ]
    write_sheet(
        ws_summary,
        ["TABLE_NAME", "COA_ACCOUNT_NAME", "CONTRACT_COUNT"],
        summary_rows,
    )
    autosize_columns(ws_summary)

    ws_index = wb.create_sheet("INDEX_MAPPING")
    index_rows = [
        [
            item["product"],
            item["table_name"],
            item["filter"],
            item["count"],
            item["coa_account_name"],
        ]
        for item in proposal.get("index_mapping", [])
    ]
    write_sheet(
        ws_index,
        [
            "PRODUCT",
            "TABLE_NAME",
            "FILTER",
            "COUNT",
            "COA_ACCOUNT_NAME",
        ],
        index_rows,
    )
    autosize_columns(ws_index)

    wb.save(OUT_XLSX)
    print(f"Written: {OUT_XLSX}")
    print(f"  ACCOUNT_SET: 1 row")
    print(f"  ACCOUNT_SET_ITEM: {len(item_rows)} rows")
    print(f"  ACCOUNT_CONTRACT_DEF_LOAD: {len(def_load_rows)} rows")
    print(f"  ACCOUNT_CONTRACT: {len(contract_rows)} rows")


if __name__ == "__main__":
    main()
