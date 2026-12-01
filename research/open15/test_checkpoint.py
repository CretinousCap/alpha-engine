"""Integrity checks for the frozen feasibility replay and opening clock observations."""
import json
import unittest

from research.open15 import replay


class CheckpointTests(unittest.TestCase):
    def test_sip_reconciliation(self):
        bars, pressure = replay.load()
        self.assertEqual(replay.replay(bars, pressure, True)["status"], "no_signal")
        trade = replay.replay(bars, pressure, False)
        result = json.loads((replay.HERE / "evidence/STX-pair-control.json").read_text())
        tv, = result["response"]["report"]["trades"]
        self.assertEqual(trade["quantity"], tv["qty"])
        self.assertLessEqual(trade["planned_risk_usd"], 250)
        for leg in ["entry", "exit"]:
            self.assertEqual(trade[leg + "_epoch"], tv[leg]["t"])
            self.assertAlmostEqual(trade[leg], tv[leg]["price"], delta=.01)
        self.assertAlmostEqual(trade["net_usd"], -105.28)

    def test_missing_footprint_fails_closed(self):
        bars, pressure = replay.load()
        pressure[0] = (None, None)
        with self.assertRaises(ValueError):
            replay.replay(bars, pressure, False)

    def test_opening_clock_observations(self):
        for symbol in ("SPY", "STX"):
            data = json.loads((replay.HERE / f"evidence/T01-{symbol}.json").read_text())
            plots = data["response"]["last_values"]["plots"]
            self.assertEqual(plots["plot_0"], 1796135400)
            self.assertEqual(plots["plot_1"] - plots["plot_0"], 30)
            self.assertEqual(plots["plot_2"], 10)
