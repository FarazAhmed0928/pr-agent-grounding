#!/usr/bin/env python3
"""
Bank Transaction Aggregator
Reads transaction CSV files, removes duplicates, converts currencies,
and produces monthly totals per category.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Iterable


DATE_FORMATS = (
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%d/%m/%Y",
    "%Y/%m/%d",
    "%d-%m-%Y",
    "%m-%d-%Y",
    "%b %d, %Y",
    "%d %b %Y",
)

# Default rates expressed as: 1 unit of CURRENCY = X units of USD
DEFAULT_RATES_TO_USD: dict[str, Decimal] = {
    "USD": Decimal("1.0"),
    "EUR": Decimal("1.08"),
    "GBP": Decimal("1.27"),
    "CAD": Decimal("0.73"),
    "AUD": Decimal("0.65"),
    "JPY": Decimal("0.0065"),
    "CHF": Decimal("1.12"),
}


@dataclass(frozen=True)
class ColumnMap:
    date: str = "date"
    description: str = "description"
    amount: str = "amount"
    currency: str = "currency"
    category: str = "category"
    transaction_id: str = "transaction_id"


@dataclass(frozen=True)
class Transaction:
    tx_date: date
    description: str
    amount: Decimal
    currency: str
    category: str
    transaction_id: str | None = None

    @property
    def dedup_key(self) -> tuple:
        if self.transaction_id:
            return ("id", self.transaction_id)
        return (
            "fields",
            self.tx_date.isoformat(),
            " ".join(self.description.lower().split()),
            self.amount.normalize(),
            self.currency.upper(),
        )


def parse_date(raw: str) -> date:
    value = raw.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Unrecognized date format: {raw!r}")


def parse_amount(raw: str) -> Decimal:
    value = raw.strip()
    if not value:
        raise ValueError("Empty amount value")

    # Handle accounting-style negatives: "(123.45)" -> "-123.45"
    negative = False
    if value.startswith("(") and value.endswith(")"):
        negative = True
        value = value[1:-1].strip()

    # Strip common currency symbols and thousands separators
    for symbol in ("$", "€", "£", "¥", ","):
        value = value.replace(symbol, "")

    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid amount: {raw!r}") from exc

    return -amount if negative else amount


def load_rates(rates_file: Path | None, inline_rates: list[str], base_currency: str) -> dict[str, Decimal]:
    """
    Loads exchange rates relative to `base_currency` (1 <CUR> = X <BASE>).
    If no rates file is given, uses DEFAULT_RATES_TO_USD (re-based if needed).
    """
    base = base_currency.upper()
    if rates_file:
        data = json.loads(rates_file.read_text(encoding="utf-8"))
        rates = {k.upper(): Decimal(str(v)) for k, v in data.items()}
    else:
        usd_base = DEFAULT_RATES_TO_USD
        if base not in usd_base and not any(r.upper().startswith(f"{base}=") for r in inline_rates):
            raise ValueError(
                f"Base currency {base!r} is not in built-in rates. "
                "Provide a --rates-file JSON mapping currencies to your base currency."
            )
        if base == "USD":
            rates = dict(usd_base)
        else:
            base_in_usd = usd_base[base]
            rates = {cur: (val / base_in_usd) for cur, val in usd_base.items()}

    for item in inline_rates:
        if "=" not in item:
            raise ValueError(f"Invalid --rate format {item!r}; expected CURRENCY=RATE (e.g., EUR=1.08)")
        cur, val = item.split("=", 1)
        rates[cur.strip().upper()] = Decimal(val.strip())

    rates[base] = Decimal("1.0")
    return rates


def read_transactions(
    paths: Iterable[Path],
    cols: ColumnMap,
    default_currency: str,
) -> tuple[list[Transaction], int]:
    """Reads CSV files and returns (unique_transactions, duplicate_count)."""
    seen_keys: set[tuple] = set()
    transactions: list[Transaction] = []
    duplicates = 0

    for path in paths:
        # utf-8-sig strips BOM if present in bank exports
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                continue

            # Normalize header whitespace
            header_map = {h.strip(): h for h in reader.fieldnames if h is not None}
            for required in (cols.date, cols.amount):
                if required not in header_map:
                    raise ValueError(f"{path}: missing required column {required!r}. Found: {list(header_map)}")

            for row_num, raw_row in enumerate(reader, start=2):
                # Skip completely blank lines
                if not any((v or "").strip() for v in raw_row.values()):
                    continue

                def get(col_name: str, default: str = "") -> str:
                    actual_key = header_map.get(col_name)
                    return (raw_row.get(actual_key) or default).strip() if actual_key else default

                try:
                    tx_date = parse_date(get(cols.date))
                    amount = parse_amount(get(cols.amount))
                except ValueError as exc:
                    raise ValueError(f"{path} line {row_num}: {exc}") from exc

                tx = Transaction(
                    tx_date=tx_date,
                    description=get(cols.description),
                    amount=amount,
                    currency=(get(cols.currency) or default_currency).upper(),
                    category=get(cols.category) or "Uncategorized",
                    transaction_id=get(cols.transaction_id) or None,
                )

                key = tx.dedup_key
                if key in seen_keys:
                    duplicates += 1
                    continue
                seen_keys.add(key)
                transactions.append(tx)

    return transactions, duplicates


def convert_amount(amount: Decimal, currency: str, base_currency: str, rates: dict[str, Decimal]) -> Decimal:
    cur = currency.upper()
    base = base_currency.upper()
    if cur == base:
        return amount
    if cur not in rates:
        raise ValueError(
            f"Missing exchange rate for {cur!r} -> {base!r}. "
            f"Pass --rate {cur}=<rate> or use --rates-file."
        )
    return amount * rates[cur]


def quantize_money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def aggregate_monthly(
    transactions: Iterable[Transaction],
    base_currency: str,
    rates: dict[str, Decimal],
) -> tuple[dict[str, dict[str, Decimal]], dict[str, Decimal]]:
    """
    Returns:
      monthly[YYYY-MM][category] = total in base currency
      category_totals[category] = grand total across all months
    """
    monthly: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    category_totals: dict[str, Decimal] = defaultdict(Decimal)

    for tx in transactions:
        month_key = tx.tx_date.strftime("%Y-%m")
        converted = convert_amount(tx.amount, tx.currency, base_currency, rates)
        monthly[month_key][tx.category] += converted
        category_totals[tx.category] += converted

    return monthly, category_totals


def format_table(
    monthly: dict[str, dict[str, Decimal]],
    category_totals: dict[str, Decimal],
    base_currency: str,
) -> str:
    if not monthly:
        return "No transactions found."

    months = sorted(monthly.keys())
    categories = sorted(category_totals.keys())

    # Build rows: Month | Category | Total (BASE)
    rows: list[tuple[str, str, str]] = []
    for month in months:
        month_sum = Decimal("0")
        for cat in categories:
            if cat in monthly[month]:
                val = quantize_money(monthly[month][cat])
                month_sum += val
                rows.append((month, cat, f"{val:,.2f} {base_currency}"))
        rows.append((month, "MONTH TOTAL", f"{quantize_money(month_sum):,.2f} {base_currency}"))
        rows.append(("---", "---", "---"))

    grand_total = quantize_money(sum(category_totals.values(), Decimal("0")))
    rows.append(("ALL", "GRAND TOTAL", f"{grand_total:,.2f} {base_currency}"))

    headers = ("Month", "Category", f"Total ({base_currency})")
    w1 = max(len(headers[0]), *(len(r[0]) for r in rows))
    w2 = max(len(headers[1]), *(len(r[1]) for r in rows))
    w3 = max(len(headers[2]), *(len(r[2]) for r in rows))

    lines = [
        f"{headers[0]:<{w1}}  {headers[1]:<{w2}}  {headers[2]:>{w3}}",
        f"{'-' * w1}  {'-' * w2}  {'-' * w3}",
    ]
    for m, c, t in rows:
        if m == "---":
            lines.append(f"{'-' * w1}  {'-' * w2}  {'-' * w3}")
        else:
            lines.append(f"{m:<{w1}}  {c:<{w2}}  {t:>{w3}}")
    return "\n".join(lines)


def write_output(
    output_path: Path,
    monthly: dict[str, dict[str, Decimal]],
    base_currency: str,
) -> None:
    suffix = output_path.suffix.lower()
    if suffix == ".json":
        payload = {
            month: {cat: str(quantize_money(val)) for cat, val in sorted(cats.items())}
            for month, cats in sorted(monthly.items())
        }
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    elif suffix == ".csv":
        with output_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["month", "category", "total", "currency"])
            for month in sorted(monthly.keys()):
                for cat in sorted(monthly[month].keys()):
                    writer.writerow([month, cat, str(quantize_money(monthly[month][cat])), base_currency])
    else:
        raise ValueError(f"Unsupported output format {suffix!r}; use .csv or .json")


def expand_inputs(inputs: list[str]) -> list[Path]:
    files: list[Path] = []
    for item in inputs:
        p = Path(item)
        if p.is_dir():
            files.extend(sorted(p.glob("*.csv")))
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(f"Input path not found: {item}")
    if not files:
        raise FileNotFoundError("No CSV files found in the specified inputs.")
    return files


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read bank transaction CSVs, deduplicate, convert currencies, and summarize monthly totals by category."
    )
    parser.add_argument("inputs", nargs="+", help="CSV files or directories containing CSV files")
    parser.add_argument("--base-currency", default="USD", help="Target currency for totals (default: USD)")
    parser.add_argument(
        "--default-currency",
        default="USD",
        help="Fallback currency if a row/file lacks a currency column (default: USD)",
    )
    parser.add_argument("--rates-file", type=Path, help="JSON file mapping currency codes to rates (1 CUR = X BASE)")
    parser.add_argument(
        "--rate",
        action="append",
        default=[],
        help="Inline rate override as CUR=RATE (1 CUR = RATE BASE). Can be passed multiple times.",
    )
    parser.add_argument("--output", type=Path, help="Optional output file (.csv or .json)")

    # Column name overrides
    parser.add_argument("--col-date", default="date", help="Date column name (default: date)")
    parser.add_argument("--col-description", default="description", help="Description column name (default: description)")
    parser.add_argument("--col-amount", default="amount", help="Amount column name (default: amount)")
    parser.add_argument("--col-currency", default="currency", help="Currency column name (default: currency)")
    parser.add_argument("--col-category", default="category", help="Category column name (default: category)")
    parser.add_argument("--col-id", default="transaction_id", help="Transaction ID column name (default: transaction_id)")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        csv_files = expand_inputs(args.inputs)
        base_currency = args.base_currency.upper()
        rates = load_rates(args.rates_file, args.rate, base_currency)
        cols = ColumnMap(
            date=args.col_date,
            description=args.col_description,
            amount=args.col_amount,
            currency=args.col_currency,
            category=args.col_category,
            transaction_id=args.col_id,
        )

        transactions, duplicates = read_transactions(csv_files, cols, args.default_currency)
        monthly, category_totals = aggregate_monthly(transactions, base_currency, rates)

        print(f"Processed {len(csv_files)} file(s): {len(transactions)} unique transactions, {duplicates} duplicate(s) removed.\n")
        print(format_table(monthly, category_totals, base_currency))

        if args.output:
            write_output(args.output, monthly, base_currency)
            print(f"\nSaved summary to {args.output}")

    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
