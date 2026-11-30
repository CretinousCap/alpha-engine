import unittest
from costs import FIXED, TIERED, bid_ask_fill
from exits import TrailingStop, vwap_exit, time_exit


class Economics(unittest.TestCase):
    def test_commission_minimum_and_cap(self):
        self.assertEqual(FIXED.order_cost(100, 50, "BUY"), 1)
        self.assertAlmostEqual(TIERED.order_cost(1000, 50, "SELL"), 3.5)
        self.assertAlmostEqual(FIXED.order_cost(1, 10, "BUY"), .1)

    def test_spread_is_already_in_quotes(self):
        self.assertEqual(bid_ask_fill(99, 101, "BUY"), 101)
        self.assertEqual(bid_ask_fill(99, 101, "SELL"), 99)


class Stops(unittest.TestCase):
    def test_long_short_and_non_loosening(self):
        long, short = TrailingStop(1, 2), TrailingStop(-1, 2)
        self.assertEqual(long.update(105, 95, 2), 101)
        self.assertEqual(short.update(105, 95, 2), 99)
        self.assertEqual(long.update(104, 96, 5), 101)
        self.assertEqual(short.update(104, 96, 5), 99)

    def test_exit_symmetry(self):
        self.assertTrue(vwap_exit(1, 99, 100))
        self.assertTrue(vwap_exit(-1, 101, 100))
        self.assertFalse(time_exit(14, 15))
        self.assertTrue(time_exit(15, 15))
