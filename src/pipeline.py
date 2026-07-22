from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


REQUIRED_COLUMNS = {
    "order_id",
    "order_date",
    "customer_id",
    "customer_segment",
    "region",
    "product_id",
    "category",
    "product_name",
    "quantity",
    "unit_price",
    "discount",
}


@dataclass(frozen=True)
class Order:
    order_id: str
    order_date: str
    customer_id: str
    customer_segment: str
    region: str
    product_id: str
    category: str
    product_name: str
    quantity: int
    unit_price: Decimal
    discount: Decimal

    @property
    def gross_sales(self) -> Decimal:
        return money(self.unit_price * self.quantity)

    @property
    def discount_amount(self) -> Decimal:
        return money(self.gross_sales * self.discount)

    @property
    def net_sales(self) -> Decimal:
        return money(self.gross_sales - self.discount_amount)


def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def read_orders(path: Path) -> list[Order]:
    with path.open(newline="", encoding="utf-8") as raw_file:
        reader = csv.DictReader(raw_file)
        missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing required columns: {', '.join(sorted(missing))}")
        return [parse_order(row) for row in reader]


def parse_order(row: dict[str, str]) -> Order:
    datetime.strptime(row["order_date"], "%Y-%m-%d")
    quantity = int(row["quantity"])
    unit_price = Decimal(row["unit_price"])
    discount = Decimal(row["discount"])
    if quantity <= 0:
        raise ValueError(f"Order {row['order_id']} has non-positive quantity")
    if unit_price < 0:
        raise ValueError(f"Order {row['order_id']} has negative unit price")
    if discount < 0 or discount > 1:
        raise ValueError(f"Order {row['order_id']} has invalid discount")

    return Order(
        order_id=row["order_id"],
        order_date=row["order_date"],
        customer_id=row["customer_id"],
        customer_segment=row["customer_segment"],
        region=row["region"],
        product_id=row["product_id"],
        category=row["category"],
        product_name=row["product_name"],
        quantity=quantity,
        unit_price=unit_price,
        discount=discount,
    )


def dedupe_orders(orders: list[Order]) -> list[Order]:
    seen: set[str] = set()
    unique: list[Order] = []
    for order in orders:
        if order.order_id in seen:
            continue
        seen.add(order.order_id)
        unique.append(order)
    return unique


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_outputs(orders: list[Order], output_dir: Path) -> None:
    customers = sorted(
        {
            (order.customer_id, order.customer_segment, order.region)
            for order in orders
        }
    )
    products = sorted(
        {
            (order.product_id, order.category, order.product_name)
            for order in orders
        }
    )
    facts = [
        {
            "order_id": order.order_id,
            "order_date": order.order_date,
            "customer_id": order.customer_id,
            "product_id": order.product_id,
            "quantity": order.quantity,
            "gross_sales": order.gross_sales,
            "discount_amount": order.discount_amount,
            "net_sales": order.net_sales,
        }
        for order in orders
    ]

    daily_sales: dict[tuple[str, str], dict[str, Decimal | int | str]] = defaultdict(
        lambda: {"orders": 0, "units": 0, "gross_sales": Decimal("0"), "net_sales": Decimal("0")}
    )
    for order in orders:
        key = (order.order_date, order.region)
        daily_sales[key]["order_date"] = order.order_date
        daily_sales[key]["region"] = order.region
        daily_sales[key]["orders"] += 1
        daily_sales[key]["units"] += order.quantity
        daily_sales[key]["gross_sales"] += order.gross_sales
        daily_sales[key]["net_sales"] += order.net_sales

    mart_rows = []
    for _, values in sorted(daily_sales.items()):
        mart_rows.append(
            {
                "order_date": values["order_date"],
                "region": values["region"],
                "orders": values["orders"],
                "units": values["units"],
                "gross_sales": money(values["gross_sales"]),
                "net_sales": money(values["net_sales"]),
            }
        )

    write_csv(
        output_dir / "dim_customers.csv",
        ["customer_id", "customer_segment", "region"],
        [{"customer_id": c, "customer_segment": s, "region": r} for c, s, r in customers],
    )
    write_csv(
        output_dir / "dim_products.csv",
        ["product_id", "category", "product_name"],
        [{"product_id": p, "category": c, "product_name": n} for p, c, n in products],
    )
    write_csv(
        output_dir / "fact_orders.csv",
        ["order_id", "order_date", "customer_id", "product_id", "quantity", "gross_sales", "discount_amount", "net_sales"],
        facts,
    )
    write_csv(
        output_dir / "mart_daily_sales.csv",
        ["order_date", "region", "orders", "units", "gross_sales", "net_sales"],
        mart_rows,
    )
    write_quality_report(output_dir / "quality_report.json", orders)


def write_quality_report(path: Path, orders: list[Order]) -> None:
    report = {
        "row_count": len(orders),
        "unique_orders": len({order.order_id for order in orders}),
        "customers": len({order.customer_id for order in orders}),
        "products": len({order.product_id for order in orders}),
        "total_net_sales": str(money(sum((order.net_sales for order in orders), Decimal("0")))),
    }
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def run_pipeline(input_path: Path, output_dir: Path) -> None:
    orders = dedupe_orders(read_orders(input_path))
    build_outputs(orders, output_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build retail analytics datasets from raw order data.")
    parser.add_argument("--input", type=Path, default=Path("data/raw/orders.csv"))
    parser.add_argument("--output", type=Path, default=Path("dist"))
    args = parser.parse_args()
    run_pipeline(args.input, args.output)
    print(f"Pipeline complete. Outputs written to {args.output}")


if __name__ == "__main__":
    main()
