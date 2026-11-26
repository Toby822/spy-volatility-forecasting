import unittest

import numpy as np
import pandas as pd

from volatility.forecast import (
    FEATURES, HORIZON, VIX_FEATURES, garch_predict, make_frame,
    paired_rmse_intervals, select_period,
)


class ForecastTests(unittest.TestCase):
    def setUp(self):
        dates = pd.bdate_range("2020-01-01", periods=900)
        self.returns = pd.Series(np.sin(np.arange(900) / 7) + 0.3, index=dates)
        self.vix = pd.Series(20 + np.cos(np.arange(900) / 11), index=dates)

    def test_target_contains_only_the_next_five_sessions(self):
        frame = make_frame(self.returns, self.vix)
        origin = 100
        future = self.returns.iloc[origin + 1:origin + 1 + HORIZON]
        self.assertAlmostEqual(frame.iloc[origin]["actual"], np.sqrt(252 * (future ** 2).mean()))
        self.assertEqual(frame.iloc[origin]["label_end"], future.index[-1])
        self.assertTrue(frame["actual"].tail(HORIZON).isna().all())

    def test_future_prices_and_current_vix_cannot_change_features(self):
        pivot = self.returns.index[300]
        original = make_frame(self.returns, self.vix)
        changed_returns = self.returns.copy()
        changed_returns.loc[changed_returns.index > pivot] *= 8
        changed_vix = self.vix.copy()
        changed_vix.loc[pivot:] *= 3
        changed = make_frame(changed_returns, changed_vix)
        columns = FEATURES + VIX_FEATURES
        pd.testing.assert_frame_equal(original.loc[:pivot, columns], changed.loc[:pivot, columns])

    def test_split_purges_labels_reaching_the_next_period(self):
        frame = make_frame(self.returns, self.vix)
        train = select_period(frame, "2020", "2020")
        validation = select_period(frame, "2021", "2021")
        purged = train.loc[train["label_end"] < validation.index.min()]
        self.assertEqual(len(train) - len(purged), HORIZON)
        self.assertLess(purged["label_end"].max(), validation.index.min())

    def test_garch_forecast_matches_direct_recursion(self):
        params = (0.1, 0.15, 0.8)
        variance = 2.0
        expected = []
        for value in self.returns.iloc[:20]:
            variance = params[0] + params[1] * value ** 2 + params[2] * variance
            horizon = [variance]
            for _ in range(HORIZON - 1):
                horizon.append(params[0] + (params[1] + params[2]) * horizon[-1])
            expected.append(np.sqrt(252 * np.mean(horizon)))
        actual = garch_predict(self.returns.iloc[:20], params, 2.0)
        np.testing.assert_allclose(actual, expected)

    def test_paired_bootstrap_preserves_identical_model_errors(self):
        predictions = pd.DataFrame({"actual": np.arange(100) + 1.0,
                                    "first": np.arange(100) + 2.0,
                                    "second": np.arange(100) + 2.0})
        intervals = paired_rmse_intervals(predictions, "first", "second")
        np.testing.assert_array_equal(intervals["rmse_difference_lower"], 0)
        np.testing.assert_array_equal(intervals["rmse_difference_upper"], 0)


if __name__ == "__main__":
    unittest.main()
