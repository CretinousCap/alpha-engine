import unittest

import pandas as pd

import analyze_pnl


class AnalyzerCoercionTests(unittest.TestCase):
    def test_null_exit_data_is_excluded_from_execution_and_wins(self):
        trades = pd.DataFrame(
            [
                {
                    "id": "valid-win",
                    "market": "crypto",
                    "final_outcome": "WIN",
                    "exit_price": 110.0,
                    "pnl_pct": 0.10,
                },
                {
                    "id": "null-win",
                    "market": "crypto",
                    "final_outcome": "WIN",
                    "exit_price": None,
                    "pnl_pct": None,
                },
                {
                    "id": "unknown-expiry",
                    "market": "crypto",
                    "final_outcome": "EXPIRED",
                    "exit_price": None,
                    "pnl_pct": None,
                },
                {
                    "id": "not-filled",
                    "market": "crypto",
                    "final_outcome": "NOT_FILLED",
                    "exit_price": 100.0,
                    "pnl_pct": 0.0,
                },
            ]
        )

        result = analyze_pnl.add_execution_metrics(trades).set_index("id")

        self.assertTrue(result.loc["valid-win", "is_executed"])
        self.assertTrue(result.loc["valid-win", "is_win"])
        self.assertFalse(result.loc["null-win", "is_executed"])
        self.assertFalse(result.loc["null-win", "is_win"])
        self.assertFalse(result.loc["unknown-expiry", "is_executed"])
        self.assertFalse(result.loc["not-filled", "is_executed"])
        self.assertEqual(result["is_executed"].sum(), 1)
        self.assertEqual(result["is_win"].sum(), 1)

    def test_null_exit_data_is_not_coerced_to_zero_pnl(self):
        trade = pd.Series(
            {
                "market": "crypto",
                "final_outcome": "EXPIRED",
                "exit_price": None,
                "pnl_pct": None,
            }
        )

        net_pnl = analyze_pnl.calculate_net_pnl(trade)

        self.assertTrue(net_pnl.isna().all())


if __name__ == "__main__":
    unittest.main()
