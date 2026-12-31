# src/data/loader.py
import pandas as pd
from pathlib import Path

"""
In this module, we clean the data and store it in processed folder.
"""

RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
PROC_DIR = Path(__file__).resolve().parents[2] / "data" / "processed"


def load_raw_prices(filename: str = "multi_asset_prices.csv") -> pd.DataFrame:
    """Load raw price CSV into a DataFrame with Date index."""
    path = RAW_DIR / filename
    df = pd.read_csv(path, index_col=0, parse_dates=True)
    df = df.sort_index()
    return df


def preprocess_prices(
    prices: pd.DataFrame,
    min_assets: int = 3,
    drop_na: bool = True,
) -> pd.DataFrame:
    """
    Filter sparse dates and carry only previously observed prices forward.

    Parameters
    ----------
    prices : pd.DataFrame
        Raw price table with a strictly increasing, unique date index.
    min_assets : int
        Require at least this many non-NA assets per day.
    drop_na : bool
        If True, drop dates with fewer than `min_assets` valid prices.

    Returns
    -------
    pd.DataFrame
        Leading gaps stay missing until the first retained quote.
    """
    if not prices.index.is_monotonic_increasing or not prices.index.is_unique:
        raise ValueError("Price dates must be increasing and unique")
    df = prices.copy()

    # Count raw observations before carrying forward any stale values.
    if drop_na:
        mask = df.notna().sum(axis=1) >= min_assets
        df = df[mask]

    df = df.ffill()

    PROC_DIR.mkdir(parents=True, exist_ok=True)
    out_path = PROC_DIR / "prices_clean.csv"
    df.to_csv(out_path)
    print(f"Saved cleaned prices to {out_path.resolve()}")

    return df


if __name__ == "__main__":
    prices = load_raw_prices()
    preprocess_prices(prices)
