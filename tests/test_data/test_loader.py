"""Offline tests for point-in-time cleaning. No historical test window is opened."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from shutil import rmtree
from tempfile import mkdtemp
from unittest import TestCase, main
from unittest.mock import patch

import pandas as pd

from src.data import loader


class PriceCleaning(TestCase):
    def setUp(self):
        self.output = Path(mkdtemp())
        self.addCleanup(rmtree, self.output)
        self.enterContext(patch.object(loader, "PROC_DIR", self.output))
        self.panel = pd.DataFrame(
            100.0,
            columns=["SPY", "TLT", "GLD", "DBC", "VNQ"],
            index=pd.bdate_range("2000-01-03", periods=12),
        )

    def clean(self, prices, **kwargs):
        with redirect_stdout(StringIO()):
            return loader.preprocess_prices(prices, **kwargs)

    def test_first_price_shock(self):
        """Perturb only the first available price. Count altered earlier cells."""
        legacy, current, trials = 0, 0, 0
        for asset in self.panel:
            for gap in (1, 2, 5, 10):
                raw = self.panel.copy()
                raw.loc[raw.index[:gap], asset] = float("nan")
                shock = raw.copy()
                shock.loc[shock.index[gap], asset] = 125.0
                trials += 1
                old = raw.ffill().bfill()
                changed = shock.ffill().bfill()
                legacy += int(old.iloc[:gap].ne(changed.iloc[:gap]).sum().sum())
                before, after = self.clean(raw), self.clean(shock)
                pd.testing.assert_index_equal(before.index, raw.index)
                self.assertEqual(after[asset].iloc[gap], 125.0)
                changed_cells = before.iloc[:gap].ne(after.iloc[:gap])
                both_missing = before.iloc[:gap].isna() & after.iloc[:gap].isna()
                current += int((changed_cells & ~both_missing).sum().sum())

        print(f"{trials} synthetic shocks | earlier prices changed: "
              f"legacy={legacy}, current={current}")
        self.assertEqual((trials, legacy, current), (20, 90, 0))

    def test_prefix_unseen_asset_and_export(self):
        raw = self.panel.copy()
        raw.loc[raw.index[:4], "DBC"] = float("nan")
        raw["VNQ"] = float("nan")
        original = raw.copy()
        prefix = self.clean(raw.iloc[:4])
        full = self.clean(raw)
        pd.testing.assert_frame_equal(raw, original)
        pd.testing.assert_frame_equal(prefix, full.iloc[:4])
        self.assertTrue(prefix[["DBC", "VNQ"]].isna().all().all())
        self.assertTrue(full["VNQ"].isna().all())
        saved = pd.read_csv(self.output / "prices_clean.csv", index_col=0, parse_dates=True)
        pd.testing.assert_frame_equal(saved, full, check_freq=False)

    def test_filter_before_fill(self):
        raw = self.panel.copy()
        raw.iloc[1, :3] = [101.0, float("nan"), float("nan")]
        raw.iloc[1, 3] = float("nan")
        raw.iloc[2, 0] = float("nan")
        cleaned = self.clean(raw)
        self.assertNotIn(raw.index[1], cleaned.index)
        self.assertEqual(cleaned.loc[raw.index[2], "SPY"], 100.0)
        for kwargs in ({"drop_na": False}, {"min_assets": 2}):
            self.assertEqual(self.clean(raw, **kwargs).iloc[2, 0], 101.0)

    def test_ambiguous_order_rejected_before_writing(self):
        for raw in (self.panel.iloc[::-1], self.panel.iloc[[0, 0, 1]]):
            with self.assertRaises(ValueError):
                self.clean(raw)
        self.assertFalse((self.output / "prices_clean.csv").exists())


if __name__ == "__main__":
    main()
