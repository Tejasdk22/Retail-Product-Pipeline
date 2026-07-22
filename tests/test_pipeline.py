from decimal import Decimal
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.append(str(Path(__file__).resolve().parents[1] / "src"))

from pipeline import dedupe_orders, parse_order, run_pipeline


class PipelineTests(unittest.TestCase):
    def test_parse_order_calculates_sales_values(self):
        order = parse_order(sample_row())

        self.assertEqual(order.gross_sales, Decimal("20.00"))
        self.assertEqual(order.discount_amount, Decimal("2.00"))
        self.assertEqual(order.net_sales, Decimal("18.00"))

    def test_dedupe_orders_keeps_first_order_id(self):
        first = parse_order(sample_row())

        self.assertEqual(dedupe_orders([first, first]), [first])

    def test_pipeline_writes_expected_outputs(self):
        input_path = Path(__file__).resolve().parents[1] / "data" / "raw" / "orders.csv"
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            run_pipeline(input_path, output_dir)

            self.assertTrue((output_dir / "dim_customers.csv").exists())
            self.assertTrue((output_dir / "dim_products.csv").exists())
            self.assertTrue((output_dir / "fact_orders.csv").exists())
            self.assertTrue((output_dir / "mart_daily_sales.csv").exists())
            self.assertTrue((output_dir / "quality_report.json").exists())


def sample_row():
    return {
        "order_id": "T001",
        "order_date": "2026-01-01",
        "customer_id": "C001",
        "customer_segment": "Consumer",
        "region": "South",
        "product_id": "P001",
        "category": "Beverages",
        "product_name": "Coffee",
        "quantity": "2",
        "unit_price": "10.00",
        "discount": "0.10",
    }


if __name__ == "__main__":
    unittest.main()
