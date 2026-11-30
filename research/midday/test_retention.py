import unittest
from replay import retention


class PeakRetention(unittest.TestCase):
    def check_path(self, direction):
        peak = 0
        flags = []
        for value in (1, 0, 5, 1.5, 1.49, -1):
            peak, bad = retention(peak, direction, direction*value, .3)
            flags.append(bad)
        self.assertEqual(flags, [False,False,False,False,True,True])
        self.assertEqual(peak,5)

    def test_long(self):
        self.check_path(1)

    def test_short(self):
        self.check_path(-1)
