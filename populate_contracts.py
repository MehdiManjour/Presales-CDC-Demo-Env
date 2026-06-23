"""Populate CDC contract database toward 170B EUR / 140k contracts (context 92382, MM_DB1)."""
from __future__ import annotations

import csv
import json
import pickle
import random
import xml.sax.saxutils as saxutils
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import oracledb

CONFIG_PATH = Path(r"C:\Tools\rfo-mcp-0.6\config.json")
OUTPUT_DIR = Path(r"C:\Users\MehdiManjour\cdc-contract-db\data")
TEMPLATE_PKL = Path(r"C:\Users\MehdiManjour\cdc-contract-db\probe_templates.pkl")

CONTEXT_ID = 92382
BOOK_CODE = "MM_DB1"
IMPORT_SOURCE = "DB_IMPORT"
PARTITION_KEY = "S00000000142"
REPORTING_DATE = date(2024, 6, 30)
SEED = 42

TARGET_ASSETS_EUR = 170_000_000_000
TARGET_LIABILITIES_EUR = 170_000_000_000
TARGET_CONTRACTS = 140_000
MAX_FILE_BYTES = 45 * 1024 * 1024  # 45 MB per export file

LOANDEPO_LIABILITY_TYPES = frozenset({"DEPOPLANSPEL", "MKTFBORROAUT"})
LOANDEPO_ASSET_TYPES = frozenset({"LOANTRADFINA"})
ACCOUNT_LIABILITY_TYPES = frozenset({"DEPOSIGHTAUT", "MKTFACCTLORO"})
ACCOUNT_ASSET_TYPES = frozenset({"LOANOVERDRAF"})


@dataclass(frozen=True)
class ProductSpec:
    key: str
    count: int
    notional_eur: float
    category: str  # asset | liability | derivative


PRODUCTS: list[ProductSpec] = [
    ProductSpec("deposits_matured", 40_000, 40e9, "liability"),
    ProductSpec("deposits_live", 40_000, 50e9, "liability"),
    ProductSpec("loans_matured", 5_000, 12e9, "asset"),
    ProductSpec("loans_live", 20_000, 38e9, "asset"),
    ProductSpec("borrowings_matured", 1_000, 6e9, "liability"),
    ProductSpec("borrowings_live", 1_000, 14e9, "liability"),
    ProductSpec("bonds", 8_000, 60e9, "asset"),
    ProductSpec("equities", 3_000, 35e9, "asset"),
    ProductSpec("funds", 2_000, 25e9, "asset"),
    ProductSpec("bond_issues", 500, 35e9, "liability"),
    ProductSpec("repos", 5_000, 25e9, "liability"),
    ProductSpec("index_securities", 200, 0, "asset"),  # underlyings for options
    ProductSpec("options", 1_000, 2e9, "derivative"),
    ProductSpec("swaps", 8_000, 30e9, "derivative"),
    ProductSpec("futures", 3_000, 10e9, "derivative"),
    ProductSpec("forex", 2_500, 5e9, "derivative"),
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


def fetch_column_names(cur, table: str) -> list[str]:
    cur.execute(
        """
        SELECT COLUMN_NAME FROM TABLE_COLUMNS
        WHERE TABLE_NAME = :t ORDER BY COLUMN_ID
        """,
        {"t": table},
    )
    return [r[0] for r in cur.fetchall()]


def serialize_value(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, Decimal):
        return format(value, "f")
    return str(value)


def row_to_list(row_map: dict, columns: list[str]) -> list[str]:
    return [serialize_value(row_map.get(c)) for c in columns]


def clone_template(template: dict) -> dict:
    out = {}
    for k, v in template.items():
        if isinstance(v, (datetime, date)):
            out[k] = v
        else:
            out[k] = v
    out["PARTITION_KEY"] = PARTITION_KEY
    if "BOOK_CODE" in out:
        out["BOOK_CODE"] = BOOK_CODE
    if "IMPORT_SOURCE" in out:
        out["IMPORT_SOURCE"] = IMPORT_SOURCE
    return out


def stamp_import_source(rows: list[dict], columns: list[str]) -> None:
    if "IMPORT_SOURCE" not in columns:
        return
    for row in rows:
        row["IMPORT_SOURCE"] = IMPORT_SOURCE


def notionals_for_target(total: float, count: int, rng: random.Random) -> list[float]:
    if count == 0:
        return []
    if total <= 0:
        return [0.0] * count
    base = total / count
    raw = [base * rng.uniform(0.6, 1.4) for _ in range(count)]
    scale = total / sum(raw)
    return [v * scale for v in raw]


def pick_cycle(items: list, i: int):
    return items[i % len(items)]


class ContractGenerator:
    def __init__(self, templates: dict, refs: dict):
        self.templates = templates
        self.refs = refs
        self.rng = random.Random(SEED)
        self.counterparties = refs["counterparties"]
        self.issuers = refs["issuers"]
        self._seq = 0

    def next_id(self, prefix: str) -> str:
        self._seq += 1
        return f"CDC_{prefix}_{self._seq:08d}"

    def make_security(self, family: str, ref: str, desc: str, issuer: str) -> dict:
        base = clone_template(
            self.templates["sec_b" if family in ("B", "F", "I") else "sec_e"]
        )
        base["SECURITY_REFERENCE"] = ref
        base["SECURITY_DESCRIPTION"] = desc
        base["SECURITY_FAMILY"] = family
        base["ISSUER_CODE"] = issuer
        base["CURRENCY_CODE"] = "EUR"
        base["BID_PRICE"] = 1
        base["OFFER_PRICE"] = 1
        base["UNITY_NOMINAL"] = 1
        base["SECURITY_TYPE"] = {
            "B": "SEC_DET_B",
            "E": "SEC_DET_E",
            "F": "SEC_DET_F",
            "I": "SEC_DET_I",
        }.get(family, base.get("SECURITY_TYPE"))
        if family == "F":
            base["IS_FUND"] = "T"
        if family == "B":
            base["AMORTIZING_TYPE"] = base.get("AMORTIZING_TYPE") or "F"
        base["ISSUE_DATE"] = date(2020, 1, 1) + timedelta(days=self._seq % 1500)
        base["MATURITY_DATE"] = date(2030, 1, 1) + timedelta(days=self._seq % 2000)
        return base

    def make_security_position(
        self,
        sec_ref: str,
        contract_ref: str,
        nominal: float,
        long_short: str = "L",
    ) -> dict:
        base = clone_template(self.templates["sp"])
        base["SECURITY_REFERENCE"] = sec_ref
        base["CONTRACT_REFERENCE"] = contract_ref
        base["NOMINAL"] = round(nominal, 2)
        base["LONG_SHORT"] = long_short
        base["VALUE_DATE"] = REPORTING_DATE
        base["BOOK_CODE"] = BOOK_CODE
        return base

    def make_loandepo(
        self,
        contract_ref: str,
        contract_type: str,
        nominal: float,
        matured: bool,
    ) -> dict:
        base = clone_template(self.templates["loandepo"])
        base["CONTRACT_REFERENCE"] = contract_ref
        base["BOOK_CODE"] = BOOK_CODE
        base["CONTRACT_TYPE"] = contract_type
        amount = abs(nominal)
        if contract_type in LOANDEPO_LIABILITY_TYPES:
            amount = -amount
        base["NOMINAL"] = round(amount, 2)
        outstanding = base.get("OUTSTANDING")
        if outstanding is not None:
            out = abs(float(outstanding))
            if contract_type in LOANDEPO_LIABILITY_TYPES:
                out = -out
            base["OUTSTANDING"] = round(out, 2)
        base["CURRENCY"] = "EUR"
        base["AMORTIZING_TYPE"] = base.get("AMORTIZING_TYPE") or "F"
        base["COUNTERPARTY_CODE"] = pick_cycle(self.counterparties, self._seq)
        base["VALUE_DATE"] = date(2018, 1, 1) + timedelta(days=self._seq % 2000)
        if matured:
            base["MATURITY_DATE"] = REPORTING_DATE - timedelta(days=30 + (self._seq % 365))
        else:
            base["MATURITY_DATE"] = REPORTING_DATE + timedelta(days=180 + (self._seq % 1800))
        return base

    def make_account(self, contract_ref: str, account_type: str, balance: float) -> dict:
        base = clone_template(self.templates["account"])
        base["ACCOUNT_REFERENCE"] = contract_ref
        base["BOOK_CODE"] = BOOK_CODE
        base["ACCOUNT_TYPE"] = account_type
        amount = abs(balance)
        if account_type in ACCOUNT_LIABILITY_TYPES:
            amount = -amount
        base["BALANCE"] = round(amount, 2)
        base["CURRENCY"] = "EUR"
        base["RATE_TYPE"] = base.get("RATE_TYPE") or "FIXED"
        base["COUNTERPARTY_CODE"] = pick_cycle(self.counterparties, self._seq)
        base["VALUE_DATE"] = REPORTING_DATE
        return base

    def make_repo(self, contract_ref: str, sec_ref: str, cash_nominal: float) -> dict:
        base = clone_template(self.templates["repo"])
        base["CONTRACT_REFERENCE"] = contract_ref
        base["BOOK_CODE"] = BOOK_CODE
        base["SECURITY_REFERENCE"] = sec_ref
        base["SECURITY_NOMINAL"] = round(cash_nominal * 1.01, 2)
        base["CASH_NOMINAL"] = round(cash_nominal, 2)
        base["CASH_NOMINAL_PLUS_ACCRUALS"] = round(cash_nominal * 1.001, 2)
        base["CASH_CURRENCY"] = "EUR"
        base["REPO_TYPE"] = base.get("REPO_TYPE") or "R"
        return base

    def make_swap(self, contract_ref: str, notional: float) -> dict:
        base = clone_template(self.templates["swap"])
        base["CONTRACT_REFERENCE"] = contract_ref
        base["BOOK_CODE"] = BOOK_CODE
        base["PAY_NOMINAL"] = round(notional, 2)
        base["REC_NOMINAL"] = round(notional, 2)
        base["PAY_RATE_TYPE"] = base.get("PAY_RATE_TYPE") or "FLOATING"
        base["REC_RATE_TYPE"] = base.get("REC_RATE_TYPE") or "FIXED"
        return base

    def make_forex(self, contract_ref: str, eur_amount: float) -> dict:
        base = clone_template(self.templates["forex"])
        base["CONTRACT_REFERENCE"] = contract_ref
        base["BOOK_CODE"] = BOOK_CODE
        sale_ccy = pick_cycle(["USD", "GBP", "CHF", "JPY"], self._seq)
        base["PURCHASE_CCY"] = "EUR"
        base["SALE_CCY"] = sale_ccy
        base["PURCHASE_CCY_NOMINAL"] = round(eur_amount, 2)
        base["SALE_CCY_NOMINAL"] = round(eur_amount * self.rng.uniform(0.9, 1.1), 2)
        base["COUNTERPARTY_CODE"] = pick_cycle(self.counterparties, self._seq)
        base["CONTRACT_TYPE"] = base.get("CONTRACT_TYPE") or "DERIFXFORWRD"
        is_spot = self._seq % 5 == 0
        base["IS_SPOT"] = "Y" if is_spot else "N"
        base["PURCHASE_DISCOUNT_CURVE_NAME"] = "Courbe_EUR"
        base["SALE_DISCOUNT_CURVE_NAME"] = f"Courbe_{sale_ccy}"
        base["TRADE_DATE"] = REPORTING_DATE - timedelta(days=30 + (self._seq % 60))
        if is_spot:
            base["VALUE_DATE"] = REPORTING_DATE
            base["UNSETTLED"] = "T"
        else:
            base["VALUE_DATE"] = REPORTING_DATE + timedelta(days=16 + (self._seq % 180))
            base["UNSETTLED"] = "F"
        base["DELETED"] = "F"
        base["EXCLUDE_FROM_NETTING"] = "F"
        base["FOR_THIRD_PARTY"] = "F"
        base["DELIVERY_TYPE"] = "DVP"
        base["DELIVERY_DATE"] = base["VALUE_DATE"]
        base["SETTLEMENT_SYS_FAILURE"] = "F"
        base["CROSS_BORDER"] = "F"
        base["STATUS4EYES"] = "V"
        base["FX_RISK_EXEMPTION"] = "F"
        return base

    def make_option(self, contract_ref: str, underlying: str, notional: float) -> dict:
        row = {c: None for c in self.refs.get("options_columns", [])}
        swap_base = clone_template(self.templates["swap"])
        for k, v in swap_base.items():
            if k in row:
                row[k] = v
        row["CONTRACT_REFERENCE"] = contract_ref
        row["BOOK_CODE"] = BOOK_CODE
        row["PARTITION_KEY"] = PARTITION_KEY
        row["CONTRACT_TYPE"] = "OPTION"
        row["CURRENCY_CODE"] = "EUR"
        row["LONG_SHORT"] = "L" if self._seq % 2 == 0 else "S"
        row["CALL_PUT"] = "C" if self._seq % 2 == 0 else "P"
        row["STRIKE"] = round(4000 + (self._seq % 2000), 4)
        row["EXPIRY_DATE"] = REPORTING_DATE + timedelta(days=90 + (self._seq % 540))
        row["FUTURE_DELIVERY_DATE"] = row["EXPIRY_DATE"]
        premium = round(0.01 + (self._seq % 40) / 1000, 4)
        row["PREMIUM"] = premium
        row["PREMIUM_CURRENCY"] = "EUR"
        row["VOLATILITY"] = round(0.12 + (self._seq % 130) / 1000, 4)
        row["DISCOUNT_FACTOR"] = 0.985
        row["EXCHANGE_CODE"] = "1000000"
        row["DISCOUNT_CURVE_NAME"] = "Courbe_EUR"
        row["LIQ_STLM"] = "K"
        row["EXCLUDE_FROM_NETTING"] = "F"
        row["FOR_THIRD_PARTY"] = "F"
        row["UNSETTLED"] = "F"
        row["DELIVERY_TYPE"] = "DVP"
        row["SETTLEMENT_SYS_FAILURE"] = "F"
        row["CROSS_BORDER"] = "F"
        row["STATUS4EYES"] = "V"
        row["IMPORT_SOURCE"] = IMPORT_SOURCE
        row["DAILY_DELIVERY"] = "F"
        row["OPTION_NATURE"] = "E"
        if "UNDERLYING_SECURITY" in row:
            row["UNDERLYING_SECURITY"] = underlying
        if "UNDERLYING_FAMILY" in row:
            row["UNDERLYING_FAMILY"] = "E"
        if "NOMINAL_POSITION" in row:
            row["NOMINAL_POSITION"] = round(notional, 2)
        if "CONTRACT_MARKET_VALUE" in row:
            row["CONTRACT_MARKET_VALUE"] = round(notional * premium, 2)
        for field in ("NOMINAL", "NOTIONAL", "PAY_NOMINAL", "REC_NOMINAL"):
            if field in row:
                row[field] = round(notional, 2)
        return row

    def make_future(self, contract_ref: str, notional: float, underlying: str = "") -> dict:
        row = {c: None for c in self.refs.get("future_columns", [])}
        swap_base = clone_template(self.templates["swap"])
        for k, v in swap_base.items():
            if k in row:
                row[k] = v
        row["CONTRACT_REFERENCE"] = contract_ref
        row["BOOK_CODE"] = BOOK_CODE
        row["PARTITION_KEY"] = PARTITION_KEY
        row["CONTRACT_TYPE"] = "FUTURE"
        row["UNDERLYING_FAMILY"] = "E"
        row["CURRENCY_CODE"] = "EUR"
        row["LONG_SHORT"] = "L" if self._seq % 2 == 0 else "S"
        row["NOMINAL_POSITION"] = round(notional, 2)
        traded = round(4000 + (self._seq % 2000), 4)
        row["TRADED_FUTURES_PRICE"] = traded
        row["QUOTED_FUTURES_PRICE"] = traded + 2
        row["CONTRACT_MARKET_VALUE"] = round(notional * 0.98, 2)
        row["FUTURE_DELIVERY_DATE"] = REPORTING_DATE + timedelta(days=90 + (self._seq % 540))
        row["EXCHANGE_CODE"] = "1000000"
        row["DISCOUNT_CURVE_NAME"] = "Courbe_EUR"
        row["LIQ_STLM"] = "K"
        row["DELIVERY_TYPE"] = "DVP"
        row["AGREED_SETTLEMENT_VALUE"] = row["CONTRACT_MARKET_VALUE"]
        row["EXCLUDE_FROM_NETTING"] = "F"
        row["FOR_THIRD_PARTY"] = "F"
        row["UNSETTLED"] = "F"
        row["SETTLEMENT_SYS_FAILURE"] = "F"
        row["CROSS_BORDER"] = "F"
        row["STATUS4EYES"] = "V"
        row["IMPORT_SOURCE"] = IMPORT_SOURCE
        row["DAILY_DELIVERY"] = "F"
        row["STOCK_FINANCING"] = "F"
        row["RIGHT_TO_RECOUP_LOSS"] = "F"
        row["FULL_RECOURSE"] = "F"
        row["OPTION_TO_VARY_SELLING_PRICE"] = "F"
        row["FLAG_ADJUSTMENT"] = "N"
        if underlying and "UNDERLYING_SECURITY" in row:
            row["UNDERLYING_SECURITY"] = underlying
        for field in ("NOMINAL", "PAY_NOMINAL", "REC_NOMINAL"):
            if field in row:
                row[field] = round(notional, 2)
        return row


def write_csv(path: Path, columns: list[str], rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(columns)
        for row in rows:
            writer.writerow(row_to_list(row, columns))


def write_xml(path: Path, table: str, columns: list[str], rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write('<?xml version="1.0" encoding="utf-8"?>\n')
        f.write(
            f'<FERMAT_IMPORT context_id="{CONTEXT_ID}" book_code="{BOOK_CODE}" table="{table}">\n'
        )
        f.write("  <METADATA>\n")
        f.write(f"    <CONTEXT_ID>{CONTEXT_ID}</CONTEXT_ID>\n")
        f.write(f"    <BOOK_CODE>{BOOK_CODE}</BOOK_CODE>\n")
        f.write(f"    <TABLE_NAME>{table}</TABLE_NAME>\n")
        f.write(f"    <ROW_COUNT>{len(rows)}</ROW_COUNT>\n")
        f.write("  </METADATA>\n")
        f.write(f'  <TABLE NAME="{table}">\n')
        for row in rows:
            f.write("    <ROW>\n")
            for col in columns:
                val = serialize_value(row.get(col))
                if val:
                    f.write(f"      <{col}>{saxutils.escape(val)}</{col}>\n")
            f.write("    </ROW>\n")
        f.write("  </TABLE>\n")
        f.write("</FERMAT_IMPORT>\n")


def _xml_row_bytes(columns: list[str], row: dict) -> int:
  lines = ["    <ROW>\n"]
  for col in columns:
      val = serialize_value(row.get(col))
      if val:
          lines.append(f"      <{col}>{saxutils.escape(val)}</{col}>\n")
  lines.append("    </ROW>\n")
  return sum(len(line.encode("utf-8")) for line in lines)


def _xml_header_bytes(table: str, row_count: int) -> int:
    header = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        f'<FERMAT_IMPORT context_id="{CONTEXT_ID}" book_code="{BOOK_CODE}" table="{table}">\n'
        "  <METADATA>\n"
        f"    <CONTEXT_ID>{CONTEXT_ID}</CONTEXT_ID>\n"
        f"    <BOOK_CODE>{BOOK_CODE}</BOOK_CODE>\n"
        f"    <TABLE_NAME>{table}</TABLE_NAME>\n"
        f"    <ROW_COUNT>{row_count}</ROW_COUNT>\n"
        "  </METADATA>\n"
        f'  <TABLE NAME="{table}">\n'
    )
    footer = "  </TABLE>\n</FERMAT_IMPORT>\n"
    return len(header.encode("utf-8")) + len(footer.encode("utf-8"))


def write_csv_split(
    table: str, columns: list[str], rows: list[dict], output_dir: Path
) -> list[dict]:
    output_dir.mkdir(parents=True, exist_ok=True)
    import io

    parts: list[dict] = []
    part_idx = 1
    chunk: list[dict] = []
    chunk_bytes = 0
    header_line = ";".join(columns) + "\n"
    header_bytes = len(("\ufeff" + header_line).encode("utf-8"))

    def flush():
        nonlocal part_idx, chunk, chunk_bytes
        if not chunk:
            return
        path = output_dir / f"{table}_part{part_idx:02d}.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(columns)
            for row in chunk:
                writer.writerow(row_to_list(row, columns))
        parts.append(
            {
                "table": table,
                "format": "csv",
                "part": part_idx,
                "path": str(path),
                "rows": len(chunk),
                "bytes": path.stat().st_size,
            }
        )
        part_idx += 1
        chunk = []
        chunk_bytes = 0

    for row in rows:
        buf = io.StringIO()
        writer = csv.writer(buf, delimiter=";")
        writer.writerow(row_to_list(row, columns))
        row_bytes = len(buf.getvalue().encode("utf-8"))
        limit = MAX_FILE_BYTES - header_bytes
        if chunk and chunk_bytes + row_bytes > limit:
            flush()
        chunk.append(row)
        chunk_bytes += row_bytes
    flush()
    return parts


def write_xml_split(
    table: str, columns: list[str], rows: list[dict], output_dir: Path
) -> list[dict]:
    output_dir.mkdir(parents=True, exist_ok=True)
    parts: list[dict] = []
    part_idx = 1
    chunk: list[dict] = []
    chunk_bytes = 0

    def flush():
        nonlocal part_idx, chunk, chunk_bytes
        if not chunk:
            return
        path = output_dir / f"{table}_part{part_idx:02d}.xml"
        write_xml(path, table, columns, chunk)
        parts.append(
            {
                "table": table,
                "format": "xml",
                "part": part_idx,
                "path": str(path),
                "rows": len(chunk),
                "bytes": path.stat().st_size,
            }
        )
        part_idx += 1
        chunk = []
        chunk_bytes = 0

    for row in rows:
        row_bytes = _xml_row_bytes(columns, row)
        wrapper = _xml_header_bytes(table, 1)
        limit = MAX_FILE_BYTES - wrapper
        if chunk and chunk_bytes + row_bytes > limit:
            flush()
        chunk.append(row)
        chunk_bytes += row_bytes
    flush()
    return parts


def write_table_exports_split(
    table: str, columns: list[str], rows: list[dict], output_dir: Path
) -> list[dict]:
    stamp_import_source(rows, columns)
    for legacy in (
        output_dir / f"{table}.csv",
        output_dir / f"{table}.xml",
    ):
        if legacy.exists():
            legacy.unlink()
    for old in output_dir.glob(f"{table}_part*.csv"):
        old.unlink()
    for old in output_dir.glob(f"{table}_part*.xml"):
        old.unlink()
    parts = write_csv_split(table, columns, rows, output_dir)
    parts.extend(write_xml_split(table, columns, rows, output_dir))
    return parts


def load_refs(cur) -> dict:
    cur.execute(
        """
        SELECT DISTINCT COUNTERPARTY_CODE FROM LOANDEPO
        WHERE COUNTERPARTY_CODE IS NOT NULL
        FETCH FIRST 100 ROWS ONLY
        """
    )
    counterparties = [r[0] for r in cur.fetchall()]
    cur.execute(
        """
        SELECT DISTINCT ISSUER_CODE FROM SECURITY
        WHERE ISSUER_CODE IS NOT NULL
        FETCH FIRST 100 ROWS ONLY
        """
    )
    issuers = [r[0] for r in cur.fetchall()]
    if not counterparties:
        counterparties = [
            "810025", "810978", "810119", "810114", "1038663",
            "810150", "813197", "813420", "811451", "810670",
        ]
    if not issuers:
        issuers = [
            "1230153", "1217111", "809971", "1220829", "1234832",
        ]
    return {
        "counterparties": counterparties,
        "issuers": issuers,
        "options_columns": fetch_column_names(cur, "OPTIONS"),
        "future_columns": fetch_column_names(cur, "FUTURE"),
    }


def generate_loandepo_account_rows(cur) -> tuple[list[str], list[dict], list[str], list[dict], list[dict]]:
    """Generate LOANDEPO and ACCOUNT rows only (same volumes as full population)."""
    templates = pickle.loads(TEMPLATE_PKL.read_bytes())["templates"]
    refs = load_refs(cur)
    gen = ContractGenerator(templates, refs)

    col_loandepo = fetch_column_names(cur, "LOANDEPO")
    col_account = fetch_column_names(cur, "ACCOUNT")
    loandepos: list[dict] = []
    accounts: list[dict] = []
    summary_products: list[dict] = []

    loandepo_keys = {
        "deposits_matured",
        "loans_matured",
        "borrowings_matured",
    }
    account_keys = {
        "deposits_live",
        "loans_live",
        "borrowings_live",
    }

    for spec in PRODUCTS:
        if spec.key not in loandepo_keys | account_keys:
            continue
        notionals = notionals_for_target(spec.notional_eur, spec.count, gen.rng)
        actual = 0.0
        if spec.key == "deposits_matured":
            for n in notionals:
                loandepos.append(
                    gen.make_loandepo(gen.next_id("LD_DEP_M"), "DEPOPLANSPEL", n, True)
                )
                actual += n
        elif spec.key == "loans_matured":
            for n in notionals:
                loandepos.append(
                    gen.make_loandepo(gen.next_id("LD_LOAN_M"), "LOANTRADFINA", n, True)
                )
                actual += n
        elif spec.key == "borrowings_matured":
            for n in notionals:
                loandepos.append(
                    gen.make_loandepo(gen.next_id("LD_BOR_M"), "MKTFBORROAUT", n, True)
                )
                actual += n
        elif spec.key == "deposits_live":
            for n in notionals:
                accounts.append(gen.make_account(gen.next_id("ACC_DEP"), "DEPOSIGHTAUT", n))
                actual += n
        elif spec.key == "loans_live":
            for n in notionals:
                accounts.append(gen.make_account(gen.next_id("ACC_LOAN"), "LOANOVERDRAF", n))
                actual += n
        elif spec.key == "borrowings_live":
            for n in notionals:
                accounts.append(gen.make_account(gen.next_id("ACC_BOR"), "MKTFACCTLORO", n))
                actual += n
        summary_products.append(
            {
                "product": spec.key,
                "target_count": spec.count,
                "target_notional_eur": spec.notional_eur,
                "actual_notional_eur": actual,
            }
        )

    return col_loandepo, loandepos, col_account, accounts, summary_products


def generate_forex_rows(cur) -> tuple[list[str], list[dict], dict]:
    """Generate FOREX rows only (2,500 contracts, €5B EUR leg total)."""
    templates = pickle.loads(TEMPLATE_PKL.read_bytes())["templates"]
    refs = load_refs(cur)
    gen = ContractGenerator(templates, refs)

    col_forex = fetch_column_names(cur, "FOREX")
    spec = next(p for p in PRODUCTS if p.key == "forex")
    notionals = notionals_for_target(spec.notional_eur, spec.count, gen.rng)
    forex: list[dict] = []
    actual = 0.0
    for n in notionals:
        ref = gen.next_id("FX")
        forex.append(gen.make_forex(ref, n))
        actual += n

    forex_full: list[dict] = []
    for row in forex:
        full = {c: row.get(c) for c in col_forex}
        for k, v in row.items():
            if k in full:
                full[k] = v
        forex_full.append(full)

    product = {
        "product": spec.key,
        "category": spec.category,
        "target_count": spec.count,
        "target_notional_eur": spec.notional_eur,
        "actual_notional_eur": actual,
    }
    return col_forex, forex_full, product


def generate_all(cur) -> dict:
    templates = pickle.loads(TEMPLATE_PKL.read_bytes())["templates"]
    refs = load_refs(cur)
    gen = ContractGenerator(templates, refs)

    col_security = fetch_column_names(cur, "SECURITY")
    col_sp = fetch_column_names(cur, "SECURITY_POSITIONS")
    col_loandepo = fetch_column_names(cur, "LOANDEPO")
    col_account = fetch_column_names(cur, "ACCOUNT")
    col_repo = fetch_column_names(cur, "REPO")
    col_options = fetch_column_names(cur, "OPTIONS")
    col_swap = fetch_column_names(cur, "SWAP")
    col_future = fetch_column_names(cur, "FUTURE")
    col_forex = fetch_column_names(cur, "FOREX")

    securities: list[dict] = []
    positions: list[dict] = []
    loandepos: list[dict] = []
    accounts: list[dict] = []
    repos: list[dict] = []
    options: list[dict] = []
    swaps: list[dict] = []
    futures: list[dict] = []
    forex: list[dict] = []

    bond_sec_refs: list[str] = []
    summary_products = []

    for spec in PRODUCTS:
        notionals = notionals_for_target(spec.notional_eur, spec.count, gen.rng)
        actual = 0.0

        if spec.key == "deposits_matured":
            for i, n in enumerate(notionals):
                ref = gen.next_id("LD_DEP_M")
                loandepos.append(gen.make_loandepo(ref, "DEPOPLANSPEL", n, matured=True))
                actual += n
        elif spec.key == "deposits_live":
            for i, n in enumerate(notionals):
                ref = gen.next_id("ACC_DEP")
                accounts.append(gen.make_account(ref, "DEPOSIGHTAUT", n))
                actual += n
        elif spec.key == "loans_matured":
            for i, n in enumerate(notionals):
                ref = gen.next_id("LD_LOAN_M")
                loandepos.append(gen.make_loandepo(ref, "LOANTRADFINA", n, matured=True))
                actual += n
        elif spec.key == "loans_live":
            for i, n in enumerate(notionals):
                ref = gen.next_id("ACC_LOAN")
                accounts.append(gen.make_account(ref, "LOANOVERDRAF", n))
                actual += n
        elif spec.key == "borrowings_matured":
            for i, n in enumerate(notionals):
                ref = gen.next_id("LD_BOR_M")
                loandepos.append(gen.make_loandepo(ref, "MKTFBORROAUT", n, matured=True))
                actual += n
        elif spec.key == "borrowings_live":
            for i, n in enumerate(notionals):
                ref = gen.next_id("ACC_BOR")
                accounts.append(gen.make_account(ref, "MKTFACCTLORO", n))
                actual += n
        elif spec.key == "bonds":
            for i, n in enumerate(notionals):
                sref = gen.next_id("BOND")
                cref = gen.next_id("POS_B")
                issuer = pick_cycle(gen.issuers, i)
                securities.append(gen.make_security("B", sref, f"CDC Bond {sref}", issuer))
                positions.append(gen.make_security_position(sref, cref, n, "L"))
                bond_sec_refs.append(sref)
                actual += n
        elif spec.key == "equities":
            for i, n in enumerate(notionals):
                sref = gen.next_id("EQ")
                cref = gen.next_id("POS_E")
                issuer = pick_cycle(gen.issuers, i)
                securities.append(gen.make_security("E", sref, f"CDC Equity {sref}", issuer))
                positions.append(gen.make_security_position(sref, cref, n, "L"))
                actual += n
        elif spec.key == "funds":
            for i, n in enumerate(notionals):
                sref = gen.next_id("FUND")
                cref = gen.next_id("POS_F")
                issuer = pick_cycle(gen.issuers, i)
                securities.append(gen.make_security("F", sref, f"CDC Fund {sref}", issuer))
                positions.append(gen.make_security_position(sref, cref, n, "L"))
                actual += n
        elif spec.key == "bond_issues":
            for i, n in enumerate(notionals):
                sref = gen.next_id("BISSUE")
                cref = gen.next_id("POS_BI")
                issuer = pick_cycle(gen.issuers, i)
                securities.append(gen.make_security("B", sref, f"CDC Bond Issue {sref}", issuer))
                positions.append(gen.make_security_position(sref, cref, n, "S"))
                bond_sec_refs.append(sref)
                actual += n
        elif spec.key == "index_securities":
            for i in range(spec.count):
                sref = gen.next_id("IDX")
                issuer = pick_cycle(gen.issuers, i)
                securities.append(gen.make_security("E", sref, f"CDC Equity Underlying {sref}", issuer))
        elif spec.key == "repos":
            if not bond_sec_refs:
                bond_sec_refs = [f"ISIN{1000 + i}" for i in range(100)]
            for i, n in enumerate(notionals):
                ref = gen.next_id("REPO")
                sec = pick_cycle(bond_sec_refs, i)
                repos.append(gen.make_repo(ref, sec, n))
                actual += n
        elif spec.key == "options":
            equity_underlying_refs = [
                s["SECURITY_REFERENCE"]
                for s in securities
                if s.get("SECURITY_FAMILY") == "E" and str(s["SECURITY_REFERENCE"]).startswith("CDC_IDX")
            ]
            if not equity_underlying_refs:
                equity_underlying_refs = ["CDC_IDX_FALLBACK"]
            for i, n in enumerate(notionals):
                ref = gen.next_id("OPT")
                opt = gen.make_option(ref, pick_cycle(equity_underlying_refs, i), n)
                options.append(opt)
                actual += n
        elif spec.key == "swaps":
            for i, n in enumerate(notionals):
                ref = gen.next_id("SWAP")
                swaps.append(gen.make_swap(ref, n))
                actual += n
        elif spec.key == "futures":
            equity_underlying_refs = [
                s["SECURITY_REFERENCE"]
                for s in securities
                if s.get("SECURITY_FAMILY") == "E" and str(s["SECURITY_REFERENCE"]).startswith("CDC_IDX")
            ]
            if not equity_underlying_refs:
                equity_underlying_refs = ["CDC_IDX_FALLBACK"]
            for i, n in enumerate(notionals):
                ref = gen.next_id("FUT")
                futures.append(gen.make_future(ref, n, pick_cycle(equity_underlying_refs, i)))
                actual += n
        elif spec.key == "forex":
            for i, n in enumerate(notionals):
                ref = gen.next_id("FX")
                forex.append(gen.make_forex(ref, n))
                actual += n

        summary_products.append(
            {
                "product": spec.key,
                "category": spec.category,
                "target_count": spec.count,
                "target_notional_eur": spec.notional_eur,
                "actual_notional_eur": actual,
            }
        )

    # Normalize option/future rows to full column keys
    options_full = []
    for row in options:
        full = {c: row.get(c) for c in col_options}
        for k, v in row.items():
            if k in full:
                full[k] = v
        options_full.append(full)
    futures_full = []
    for row in futures:
        full = {c: row.get(c) for c in col_future}
        for k, v in row.items():
            if k in full:
                full[k] = v
        futures_full.append(full)

    tables = {
        "SECURITY": (col_security, securities),
        "SECURITY_POSITIONS": (col_sp, positions),
        "LOANDEPO": (col_loandepo, loandepos),
        "ACCOUNT": (col_account, accounts),
        "REPO": (col_repo, repos),
        "OPTIONS": (col_options, options_full),
        "SWAP": (col_swap, swaps),
        "FUTURE": (col_future, futures_full),
        "FOREX": (col_forex, forex),
    }

    for table, (cols, rows) in tables.items():
        stamp_import_source(rows, cols)
        csv_path = OUTPUT_DIR / f"{table}.csv"
        xml_path = OUTPUT_DIR / f"{table}.xml"
        write_csv(csv_path, cols, rows)
        write_xml(xml_path, table, cols, rows)
        print(f"Wrote {table}: {len(rows)} rows -> {csv_path}")

    assets = sum(
        p["actual_notional_eur"]
        for p in summary_products
        if p["category"] == "asset"
    )
    liabilities = sum(
        p["actual_notional_eur"]
        for p in summary_products
        if p["category"] == "liability"
    )
    contracts = (
        len(loandepos)
        + len(accounts)
        + len(positions)
        + len(repos)
        + len(options_full)
        + len(swaps)
        + len(futures_full)
        + len(forex)
    )

    summary = {
        "context_id": CONTEXT_ID,
        "book_code": BOOK_CODE,
        "reporting_date": REPORTING_DATE.isoformat(),
        "target_contracts": TARGET_CONTRACTS,
        "actual_contracts": contracts,
        "target_assets_eur": TARGET_ASSETS_EUR,
        "actual_assets_eur": assets,
        "target_liabilities_eur": TARGET_LIABILITIES_EUR,
        "actual_liabilities_eur": liabilities,
        "securities_count": len(securities),
        "import_source": IMPORT_SOURCE,
        "products": summary_products,
        "table_row_counts": {t: len(rows) for t, (_, rows) in tables.items()},
    }
    (OUTPUT_DIR / "population_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = connect()
    cur = conn.cursor()
    cur.callproc("PACK_CONTEXT.CONTEXTID_OPEN", [CONTEXT_ID])
    summary = generate_all(cur)
    conn.close()
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
