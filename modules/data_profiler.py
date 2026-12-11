"""Data quality profiling helpers."""
import pandas as pd

def profile_data(df: pd.DataFrame) -> dict:
    missing = df.isna().sum()
    duplicate_rows = int(df.duplicated().sum())
    return {
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "duplicate_rows": duplicate_rows,
        "missing_cells": int(missing.sum()),
        "missing_by_column": {
            str(k): int(v) for k, v in missing.items() if int(v) > 0
        },
        "dtypes": {str(k): str(v) for k, v in df.dtypes.items()},
    }
