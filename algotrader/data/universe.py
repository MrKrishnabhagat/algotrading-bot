"""Load the tradable universe from a bundled CSV."""
from __future__ import annotations

from pathlib import Path
from typing import List

import pandas as pd


def load_universe(csv_path: str | Path) -> pd.DataFrame:
    """Return DataFrame with normalised columns SYMBOL, NAME, SECTOR."""
    df = pd.read_csv(csv_path)
    df.columns = df.columns.str.strip().str.upper()
    if "SYMBOL" not in df.columns:
        raise ValueError(f"Universe CSV {csv_path} must contain a SYMBOL column")
    df["SYMBOL"] = df["SYMBOL"].astype(str).str.strip()
    for col in ("NAME", "SECTOR"):
        if col not in df.columns:
            df[col] = ""
    return df[["SYMBOL", "NAME", "SECTOR"]].dropna(subset=["SYMBOL"])


def symbols(df: pd.DataFrame) -> List[str]:
    return df["SYMBOL"].tolist()
