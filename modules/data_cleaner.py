"""Conservative, auditable cleaning for common retail sales schemas."""
from __future__ import annotations
import re
import numpy as np
import pandas as pd

ALIASES = {
    "ordernumber": "order_id", "order_number": "order_id", "orderid": "order_id",
    "orderdate": "order_date", "order_date_time": "order_date",
    "quantityordered": "quantity", "qty": "quantity",
    "priceeach": "unit_price", "price_each": "unit_price", "unitprice": "unit_price",
    "sales": "sales_amount", "revenue": "sales_amount", "total_sales": "sales_amount",
    "customername": "customer_name", "productline": "product_line",
    "productname": "product_name", "customerid": "customer_id",
    "productcode": "product_code", "paymentmethod": "payment_method",
    "salesrep": "sales_rep", "countryname": "country",
    "postal_code": "postalcode", "territoryname": "territory",
}
TEXT_COLUMNS = ["customer_name", "product_name", "product_line", "category", "region",
                "country", "territory", "status", "payment_method", "sales_rep",
                "customer_id", "order_id", "product_code"]

def _normalize_header(value):
    name = re.sub(r"[^a-zA-Z0-9]+", "_", str(value).strip()).strip("_").lower()
    return ALIASES.get(name, name)

def clean_sales_data(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = raw.copy()
    original_rows = len(df)
    log = []
    df.columns = [_normalize_header(c) for c in df.columns]
    # If aliases collide, keep the first non-null value in each row.
    if df.columns.duplicated().any():
        merged = {}
        for col in dict.fromkeys(df.columns):
            positions = [i for i, c in enumerate(df.columns) if c == col]
            part = df.iloc[:, positions]
            merged[col] = part.bfill(axis=1).iloc[:, 0] if len(positions) > 1 else part.iloc[:, 0]
        df = pd.DataFrame(merged, index=df.index)
    log.append("Standardized column names and mapped recognized sales-data aliases.")

    for col in TEXT_COLUMNS:
        if col in df.columns:
            df[col] = df[col].astype("string").str.strip()
            df[col] = df[col].replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})
            if col in {"customer_name", "product_name", "product_line", "category",
                       "payment_method", "sales_rep", "country", "territory"}:
                df[col] = df[col].str.replace(r"\s+", " ", regex=True).str.title()
    log.append("Trimmed whitespace and standardized text/category formatting.")

    if "order_date" in df.columns:
        parsed = pd.to_datetime(df["order_date"], errors="coerce", dayfirst=False)
        # Retry day-first only for values that did not parse in the first pass.
        if parsed.isna().any():
            retry = pd.to_datetime(df.loc[parsed.isna(), "order_date"], errors="coerce", dayfirst=True)
            parsed.loc[parsed.isna()] = retry
        invalid_dates = int(parsed.isna().sum())
        df["order_date"] = parsed
        if invalid_dates:
            log.append(f"Found {invalid_dates} missing or invalid order dates; retained as null.")

    numeric_cols = ["quantity", "unit_price", "discount", "sales_amount", "cost",
                    "order_line_number", "quarter_id", "month_id", "year_id", "msrp"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    log.append("Converted recognized numeric fields; invalid values were set to null.")

    if "discount" in df.columns:
        pct = df["discount"].between(1, 100, inclusive="both")
        df.loc[pct, "discount"] = df.loc[pct, "discount"] / 100
        invalid = df["discount"].notna() & ~df["discount"].between(0, 1)
        df.loc[invalid, "discount"] = np.nan
        df["discount"] = df["discount"].fillna(0)
        log.append("Normalized discounts to fractions from 0 to 1.")

    for col in ["quantity", "unit_price", "cost"]:
        if col in df.columns:
            df.loc[df[col].notna() & (df[col] <= 0), col] = np.nan

    if {"quantity", "unit_price", "discount", "sales_amount"}.issubset(df.columns):
        expected = df["quantity"] * df["unit_price"] * (1 - df["discount"])
        missing_sales = df["sales_amount"].isna()
        df.loc[missing_sales & expected.notna(), "sales_amount"] = expected
        mismatch = df["sales_amount"].notna() & expected.notna() & ((df["sales_amount"] - expected).abs() > 1.0)
        mismatch_count = int(mismatch.sum())
        df.loc[mismatch, "sales_amount"] = expected[mismatch]
        log.append(f"Recomputed missing sales amounts and corrected {mismatch_count} inconsistent totals.")

    before = len(df)
    df = df.drop_duplicates()
    removed = before - len(df)
    log.append(f"Removed {removed} exact duplicate rows.")

    critical = [c for c in ["order_id", "order_date", "quantity", "unit_price"] if c in df.columns]
    if critical:
        df["data_quality_status"] = np.where(df[critical].isna().any(axis=1), "Needs review", "Valid")
    else:
        df["data_quality_status"] = "Needs review"
        log.append("No recognized transaction-critical fields were found; schema requires review.")

    report = {
        "original_rows": int(original_rows), "cleaned_rows": int(len(df)),
        "duplicate_rows_removed": int(removed),
        "rows_needing_review": int((df["data_quality_status"] == "Needs review").sum()),
        "rows_valid": int((df["data_quality_status"] == "Valid").sum()),
        "cleaning_steps": log,
    }
    return df.reset_index(drop=True), report
