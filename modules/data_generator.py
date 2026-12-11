"""Generate a realistic synthetic retail sales dataset with intentional quality issues."""
from __future__ import annotations
import numpy as np
import pandas as pd

def generate_sales_data(n_rows: int = 5000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    products = {
        "Laptop Pro 14": ("Electronics", 78000, 59000),
        "Wireless Mouse": ("Electronics", 1200, 520),
        "Office Chair": ("Furniture", 9500, 6100),
        "Standing Desk": ("Furniture", 24500, 16500),
        "Coffee Maker": ("Home & Kitchen", 4200, 2600),
        "Water Bottle": ("Accessories", 650, 220),
        "Running Shoes": ("Sports", 5200, 3100),
        "Yoga Mat": ("Sports", 1400, 650),
        "Smart Watch": ("Electronics", 12500, 8100),
        "Backpack": ("Accessories", 2100, 950),
    }
    product_names = list(products)
    chosen = rng.choice(product_names, n_rows)
    quantity = rng.integers(1, 8, n_rows)
    dates = pd.Timestamp("2023-01-01") + pd.to_timedelta(
        rng.integers(0, 365 * 3, n_rows), unit="D"
    )
    unit_prices = np.array([products[p][1] for p in chosen], dtype=float)
    unit_costs = np.array([products[p][2] for p in chosen], dtype=float)
    discount = rng.choice([0, 0.05, 0.10, 0.15, 0.20], n_rows,
                          p=[0.35, 0.20, 0.25, 0.15, 0.05])
    sales = quantity * unit_prices * (1 - discount)
    costs = quantity * unit_costs
    regions = rng.choice(["North", "South", "East", "West", "Central"], n_rows)
    reps = rng.choice(["Aarav Shah", "Diya Patel", "Kabir Rao", "Meera Iyer",
                       "Arjun Nair", "Sara Khan"], n_rows)
    payment = rng.choice(["UPI", "Credit Card", "Debit Card", "Cash", "Net Banking"], n_rows)

    df = pd.DataFrame({
        "order_id": [f"ORD-{i:06d}" for i in range(1, n_rows + 1)],
        "order_date": dates,
        "customer_id": [f"CUST-{x:05d}" for x in rng.integers(1, 1201, n_rows)],
        "customer_name": rng.choice(
            ["Aditi Sharma", "Rahul Verma", "Priya Singh", "Rohan Gupta",
             "Ananya Das", "Vikram Joshi", "Neha Reddy", "Ishaan Mehta"], n_rows
        ),
        "product_name": chosen,
        "category": [products[p][0] for p in chosen],
        "region": regions,
        "quantity": quantity,
        "unit_price": unit_prices,
        "discount": discount,
        "sales_amount": np.round(sales, 2),
        "cost": np.round(costs, 2),
        "payment_method": payment,
        "sales_rep": reps,
    })

    # Inject realistic quality issues.
    for col, frac in [("customer_name", .025), ("region", .012),
                      ("payment_method", .015), ("sales_rep", .01)]:
        idx = rng.choice(df.index, int(n_rows * frac), replace=False)
        df.loc[idx, col] = None

    # Inconsistent text values and whitespace.
    idx = rng.choice(df.index, int(n_rows * .035), replace=False)
    df.loc[idx, "region"] = df.loc[idx, "region"].astype(str).str.lower() + " "
    idx = rng.choice(df.index, int(n_rows * .025), replace=False)
    df.loc[idx, "product_name"] = " " + df.loc[idx, "product_name"].astype(str).str.upper() + " "

    # Invalid numeric values and missing values.
    idx = rng.choice(df.index, int(n_rows * .008), replace=False)
    df.loc[idx, "quantity"] = -1
    idx = rng.choice(df.index, int(n_rows * .006), replace=False)
    df.loc[idx, "unit_price"] = np.nan
    idx = rng.choice(df.index, int(n_rows * .006), replace=False)
    df.loc[idx, "discount"] = 1.5
    idx = rng.choice(df.index, int(n_rows * .005), replace=False)
    df.loc[idx, "sales_amount"] = np.nan

    # A small number of dates in alternate string formats.
    idx = rng.choice(df.index, int(n_rows * .02), replace=False)
    df["order_date"] = df["order_date"].astype(object)
    df.loc[idx, "order_date"] = pd.to_datetime(df.loc[idx, "order_date"]).dt.strftime("%d/%m/%Y")

    # Duplicate some records.
    duplicate_count = max(1, int(n_rows * .01))
    duplicates = df.sample(duplicate_count, random_state=seed)
    df = pd.concat([df, duplicates], ignore_index=True)

    # Shuffle to avoid duplicates being grouped at the end.
    return df.sample(frac=1, random_state=seed).reset_index(drop=True)
