
"""Dynamic analytics helpers with normalized column-name detection."""

import re
import pandas as pd


COLUMN_CANDIDATES = {
    "revenue": [
        "total_amount", "totalamount",
        "amount_paid", "amountpaid",
        "net_sales", "netsales",
        "net_revenue", "netrevenue",
        "total_revenue", "totalrevenue",
        "sales_amount", "salesamount",
        "total_sales", "totalsales",
        "sales", "revenue", "amount",
    ],
    "order": [
        "order_id", "orderid", "order_number",
        "ordernumber", "invoice_no", "invoiceno",
        "invoice", "transaction_id",
    ],
    "date": [
        "order_date", "orderdate",
        "invoice_date", "invoicedate",
        "transaction_date", "transactiondate",
        "date",
    ],
    "product": [
        "product_name", "productname",
        "item_name", "itemname",
        "product", "product_line", "productline",
        "category",
    ],
    "country": [
        "country", "market", "region", "territory",
    ],
    "customer": [
        "customer_name", "customername",
        "customer_id", "customerid", "customer",
    ],
    "quantity": [
        "quantity", "quantity_ordered",
        "quantityordered", "qty",
        "units_sold", "unitssold", "units",
    ],
}


def normalize_column_name(name):
    """Ignore capitalization, spaces, underscores and punctuation."""
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def find_column(df, role):
    """Find a matching column and return its original name."""
    if role not in COLUMN_CANDIDATES:
        return None

    normalized_columns = {
        normalize_column_name(col): col
        for col in df.columns
    }

    for candidate in COLUMN_CANDIDATES[role]:
        normalized_candidate = normalize_column_name(candidate)

        if normalized_candidate in normalized_columns:
            return normalized_columns[normalized_candidate]

    return None


def detect_columns(df):
    """Identify likely business columns in an uploaded dataset."""
    return {
        role: find_column(df, role)
        for role in COLUMN_CANDIDATES
    }


def numeric_series(df, col):
    if col:
        return pd.to_numeric(df[col], errors="coerce")

    return pd.Series(index=df.index, dtype="float64")


def date_series(df, col):
    if col:
        return pd.to_datetime(df[col], errors="coerce")

    return pd.Series(index=df.index, dtype="datetime64[ns]")


def summarize(df):
    columns = detect_columns(df)

    revenue_col = columns["revenue"]
    order_col = columns["order"]
    quantity_col = columns["quantity"]

    revenue = numeric_series(df, revenue_col)

    total_revenue = (
        float(revenue.sum(min_count=1))
        if revenue.notna().any()
        else None
    )

    total_orders = (
        int(df[order_col].nunique(dropna=True))
        if order_col
        else None
    )

    avg_order_value = (
        total_revenue / total_orders
        if total_revenue is not None and total_orders
        else None
    )

    total_units = (
        float(numeric_series(df, quantity_col).sum())
        if quantity_col
        else None
    )

    return {
        "revenue_col": revenue_col,
        "order_col": order_col,
        "quantity_col": quantity_col,
        "total_revenue": total_revenue,
        "total_orders": total_orders,
        "average_order_value": avg_order_value,
        "total_units": total_units,
    }


def grouped_sales(df, dimension, revenue_col, limit=None):
    if not dimension or not revenue_col:
        return pd.DataFrame()

    work = df[[dimension, revenue_col]].copy()

    work[revenue_col] = pd.to_numeric(
        work[revenue_col], errors="coerce"
    )

    work[dimension] = (
        work[dimension].fillna("Unknown").astype(str)
    )

    result = (
        work.groupby(dimension, dropna=False)[revenue_col]
        .sum()
        .sort_values(ascending=False)
        .reset_index()
    )

    if limit:
        result = result.head(limit)

    return result


def monthly_sales(df, date_col, revenue_col):
    if not date_col or not revenue_col:
        return pd.DataFrame()

    work = pd.DataFrame({
        "Date": date_series(df, date_col),
        "Revenue": numeric_series(df, revenue_col),
    }).dropna()

    if work.empty:
        return work

    work["Month"] = (
        work["Date"].dt.to_period("M").dt.to_timestamp()
    )

    return (
        work.groupby("Month", as_index=False)["Revenue"]
        .sum()
        .sort_values("Month")
    )
