"""Load CDC_SET COA configuration into Oracle context 92382."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
BASE = Path(r"C:\Users\MehdiManjour\cdc-contract-db\data\coa_mapping")
PROPOSAL = BASE / "cdc_set_proposal.json"
ACCOUNT_CONTRACT_CSV = BASE / "cdc_account_contract_all.csv"
CONTEXT_ID = 92382
CDC_SET_NAME = "CDC_SET"
DATA_PARTITION = "S00000000142"
BATCH = 5000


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


def set_triggers(cur, table: str, enable: bool) -> None:
    cur.execute(f"ALTER TABLE {table} {'ENABLE' if enable else 'DISABLE'} ALL TRIGGERS")


def main():
    proposal = json.loads(PROPOSAL.read_text(encoding="utf-8"))
    account_set = proposal["account_set"]
    param_pk = account_set["partition_key"]
    new_rules = proposal["account_contract_def"]["new_cdc_rules"]

    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])

    # --- ACCOUNT_SET (reuse existing CDC_SET if present) ---
    cur.execute(
        """
        SELECT account_set_id FROM account_set
        WHERE account_set_name = :name AND partition_key = :pk
        """,
        {"name": CDC_SET_NAME, "pk": param_pk},
    )
    row = cur.fetchone()
    if row:
        cdc_set_id = row[0]
        cur.execute(
            """
            UPDATE account_set
            SET description = :description
            WHERE account_set_id = :account_set_id
            """,
            {
                "account_set_id": cdc_set_id,
                "description": account_set["description"],
            },
        )
        print(f"ACCOUNT_SET '{CDC_SET_NAME}' exists (id={cdc_set_id}), description updated")
    else:
        cdc_set_id = account_set["account_set_id"]
        cur.execute(
            """
            INSERT INTO account_set (
                partition_key, account_set_id, account_set_name, description
            ) VALUES (:partition_key, :account_set_id, :account_set_name, :description)
            """,
            {
                "partition_key": param_pk,
                "account_set_id": cdc_set_id,
                "account_set_name": CDC_SET_NAME,
                "description": account_set["description"],
            },
        )
        print(f"Inserted ACCOUNT_SET '{CDC_SET_NAME}' (id={cdc_set_id})")

    # --- ACCOUNT_SET_ITEM ---
    cur.execute(
        "DELETE FROM account_set_item WHERE account_set_id = :id",
        {"id": cdc_set_id},
    )
    deleted_items = cur.rowcount
    item_rows = [
        (param_pk, cdc_set_id, item["coa_node_name"])
        for item in proposal["account_set_items"]
    ]
    cur.executemany(
        """
        INSERT INTO account_set_item (
            partition_key, account_set_id, coa_node_name
        ) VALUES (:1, :2, :3)
        """,
        item_rows,
    )
    print(f"ACCOUNT_SET_ITEM: deleted {deleted_items}, inserted {len(item_rows)}")

    # --- ACCOUNT_CONTRACT_DEF (new CDC rules only) ---
    set_triggers(cur, "ACCOUNT_CONTRACT_DEF", False)
    inserted_defs = 0
    updated_defs = 0
    for rule in new_rules:
        cur.execute(
            """
            SELECT COUNT(*) FROM account_contract_def
            WHERE partition_key = :pk
              AND coa_account_name = :coa
              AND run_order = :run_order
            """,
            {
                "pk": param_pk,
                "coa": rule["coa_account_name"],
                "run_order": rule["run_order"],
            },
        )
        if cur.fetchone()[0] == 0:
            cur.execute(
                """
                INSERT INTO account_contract_def (
                    partition_key, coa_account_name, run_order,
                    sql_expression, is_valid
                ) VALUES (
                    :partition_key, :coa_account_name, :run_order,
                    :sql_expression, 'T'
                )
                """,
                {
                    "partition_key": param_pk,
                    "coa_account_name": rule["coa_account_name"],
                    "run_order": rule["run_order"],
                    "sql_expression": rule["sql_expression"],
                },
            )
            inserted_defs += 1
        else:
            cur.execute(
                """
                UPDATE account_contract_def
                SET sql_expression = :sql_expression, is_valid = 'T'
                WHERE partition_key = :partition_key
                  AND coa_account_name = :coa_account_name
                  AND run_order = :run_order
                """,
                {
                    "partition_key": param_pk,
                    "coa_account_name": rule["coa_account_name"],
                    "run_order": rule["run_order"],
                    "sql_expression": rule["sql_expression"],
                },
            )
            updated_defs += 1
    set_triggers(cur, "ACCOUNT_CONTRACT_DEF", True)
    print(f"ACCOUNT_CONTRACT_DEF: inserted {inserted_defs}, updated {updated_defs}")

    # --- ACCOUNT_CONTRACT (CDC perimeter) ---
    set_triggers(cur, "ACCOUNT_CONTRACT", False)
    cur.execute(
        """
        DELETE FROM account_contract
        WHERE partition_key = :param_pk
          AND partition_key_data = :data_pk
          AND contract_ref LIKE 'CDC_%'
        """,
        {"param_pk": param_pk, "data_pk": DATA_PARTITION},
    )
    deleted_ac = cur.rowcount
    print(f"ACCOUNT_CONTRACT: deleted {deleted_ac} existing CDC rows")

    batch: list[dict] = []
    total = 0
    with ACCOUNT_CONTRACT_CSV.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            batch.append(
                {
                    "partition_key": row["partition_key"],
                    "table_name": row["table_name"],
                    "contract_ref": row["contract_ref"],
                    "partition_key_data": row["partition_key_data"],
                    "coa_account_name": row["coa_account_name"],
                    "import_source": row["import_source"] or None,
                }
            )
            if len(batch) >= BATCH:
                cur.executemany(
                    """
                    INSERT INTO account_contract (
                        partition_key, table_name, contract_ref,
                        partition_key_data, coa_account_name, import_source
                    ) VALUES (
                        :partition_key, :table_name, :contract_ref,
                        :partition_key_data, :coa_account_name, :import_source
                    )
                    """,
                    batch,
                )
                total += len(batch)
                print(f"  ACCOUNT_CONTRACT inserted {total:,}...")
                batch.clear()
        if batch:
            cur.executemany(
                """
                INSERT INTO account_contract (
                    partition_key, table_name, contract_ref,
                    partition_key_data, coa_account_name, import_source
                ) VALUES (
                    :partition_key, :table_name, :contract_ref,
                    :partition_key_data, :coa_account_name, :import_source
                )
                """,
                batch,
            )
            total += len(batch)
    set_triggers(cur, "ACCOUNT_CONTRACT", True)
    print(f"ACCOUNT_CONTRACT: inserted {total:,} rows")

    conn.commit()

    # Verify
    cur.execute(
        "SELECT COUNT(*) FROM account_set WHERE account_set_name = 'CDC_SET'"
    )
    print(f"\nVerify ACCOUNT_SET: {cur.fetchone()[0]}")
    cur.execute(
        "SELECT COUNT(*) FROM account_set_item WHERE account_set_id = :id",
        {"id": cdc_set_id},
    )
    print(f"Verify ACCOUNT_SET_ITEM: {cur.fetchone()[0]}")
    cur.execute(
        """
        SELECT COUNT(*) FROM account_contract
        WHERE partition_key_data = :data_pk
          AND contract_ref LIKE 'CDC_%'
        """,
        {"data_pk": DATA_PARTITION},
    )
    print(f"Verify ACCOUNT_CONTRACT (CDC): {cur.fetchone()[0]}")

    conn.close()
    print("\nDone — context 92382 updated.")


if __name__ == "__main__":
    main()
