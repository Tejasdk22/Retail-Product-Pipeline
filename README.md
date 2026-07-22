# Retail Analytics Data Pipeline

Python data pipeline that turns raw retail order data into analytics-ready dimensional tables and a daily sales mart.

## What It Does

- Validates raw CSV order data
- Deduplicates repeated order IDs
- Calculates gross sales, discount amount, and net sales
- Builds `dim_customers`, `dim_products`, `fact_orders`, and `mart_daily_sales`
- Writes a JSON quality report

## Run

```bash
python3 src/pipeline.py --input data/raw/orders.csv --output dist
```

## Test

```bash
python3 -m unittest discover -s tests
```

## Outputs

Generated files are written to `dist/`.

This project is intentionally domain-neutral and is not based on employer data.
