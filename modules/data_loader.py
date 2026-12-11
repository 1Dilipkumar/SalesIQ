"""Load CSV and Excel files into pandas DataFrames."""
from pathlib import Path
import pandas as pd

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls"}

def load_uploaded_file(uploaded_file) -> pd.DataFrame:
    suffix = Path(uploaded_file.name).suffix.lower()
    if suffix == ".csv":
        # Try common encodings without silently dropping characters.
        try:
            uploaded_file.seek(0)
            return pd.read_csv(uploaded_file)
        except UnicodeDecodeError:
            uploaded_file.seek(0)
            return pd.read_csv(uploaded_file, encoding="latin-1")
    if suffix in {".xlsx", ".xls"}:
        uploaded_file.seek(0)
        return pd.read_excel(uploaded_file)
    raise ValueError(f"Unsupported file type: {suffix}. Upload CSV or Excel.")
