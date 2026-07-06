import datetime
import sqlite3
import unittest

import evaluator


SIGNAL = (
    "signal-1",
    "crypto",
    "BTCUSDT",
    "LONG",
    100.0,
    110.0,
    90.0,
    "2026-07-06T10:00:00Z",
    "2026-07-06T11:00:00Z",
)


def make_connection():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """
        CREATE TABLE signals (
            id TEXT PRIMARY KEY,
            market TEXT,
            asset TEXT,
            direction TEXT,
            entry REAL,
            tp_1 REAL,
            sl REAL,
            timestamp TEXT,
            expires_at TEXT,
            status TEXT,
            exit_price REAL,
            exit_time TEXT,
            pnl_pct REAL,
            hit_tp BOOLEAN,
            hit_sl BOOLEAN,
            final_outcome TEXT
        )
        """
    )
    return conn


def insert_signal(conn, signal=SIGNAL, status="OPEN"):
    conn.execute(
        """
        INSERT INTO signals (
            id, market, asset, direction, entry, tp_1, sl,
            timestamp, expires_at, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (*signal, status),
    )
    conn.commit()


class ExpirySelectionTests(unittest.TestCase):
    def test_position_is_due_at_exact_expiry(self):
        conn = make_connection()
        insert_signal(conn)

        due = evaluator.get_due_open_signals(
            conn,
            now=datetime.datetime(2026, 7, 6, 11, 0, tzinfo=datetime.timezone.utc),
        )

        self.assertEqual(due, [SIGNAL])

    def test_position_is_not_due_before_expiry(self):
        conn = make_connection()
        insert_signal(conn)

        due = evaluator.get_due_open_signals(
            conn,
            now=datetime.datetime(2026, 7, 6, 10, 59, 59, tzinfo=datetime.timezone.utc),
        )

        self.assertEqual(due, [])

    def test_offset_timestamp_is_compared_in_utc(self):
        conn = make_connection()
        offset_signal = (*SIGNAL[:-1], "2026-07-06T13:00:00+02:00")
        insert_signal(conn, offset_signal)

        due = evaluator.get_due_open_signals(
            conn,
            now=datetime.datetime(2026, 7, 6, 11, 0, tzinfo=datetime.timezone.utc),
        )

        self.assertEqual(due, [offset_signal])


class EvaluationTests(unittest.TestCase):
    def test_tp_closes_as_win(self):
        result = evaluator.evaluate_signal(
            SIGNAL,
            [
                {"time": "2026-07-06T10:15:00Z", "high": 105.0, "low": 99.0, "close": 102.0},
                {"time": "2026-07-06T10:30:00Z", "high": 111.0, "low": 101.0, "close": 108.0},
            ],
        )

        self.assertEqual(result["final_outcome"], "WIN")
        self.assertEqual(result["hit_tp"], 1)
        self.assertEqual(result["exit_price"], 110.0)

    def test_wick_collision_conservatively_closes_at_sl(self):
        result = evaluator.evaluate_signal(
            SIGNAL,
            [{"time": "2026-07-06T10:30:00Z", "high": 111.0, "low": 89.0, "close": 100.0}],
        )

        self.assertEqual(result["final_outcome"], "LOSS")
        self.assertEqual(result["hit_sl"], 1)
        self.assertEqual(result["exit_price"], 90.0)

    def test_no_barrier_closes_at_expiry(self):
        result = evaluator.evaluate_signal(
            SIGNAL,
            [{"time": "2026-07-06T10:59:00Z", "high": 105.0, "low": 95.0, "close": 103.0}],
        )

        self.assertEqual(result["final_outcome"], "EXPIRED")
        self.assertEqual(result["exit_time"], SIGNAL[-1])
        self.assertEqual(result["exit_price"], 103.0)

    def test_tp_before_entry_touch_does_not_create_phantom_win(self):
        result = evaluator.evaluate_signal(
            SIGNAL,
            [
                {"time": "2026-07-06T10:15:00Z", "high": 111.0, "low": 105.0, "close": 108.0},
                {"time": "2026-07-06T10:30:00Z", "high": 104.0, "low": 99.0, "close": 102.0},
            ],
        )

        self.assertEqual(result["final_outcome"], "EXPIRED")
        self.assertEqual(result["hit_tp"], 0)

    def test_entry_never_touched_closes_as_not_filled(self):
        result = evaluator.evaluate_signal(
            SIGNAL,
            [
                {"time": "2026-07-06T10:15:00Z", "high": 109.0, "low": 105.0, "close": 107.0},
                {"time": "2026-07-06T10:30:00Z", "high": 108.0, "low": 103.0, "close": 104.0},
            ],
        )

        self.assertEqual(result["final_outcome"], "NOT_FILLED")
        self.assertEqual(result["exit_price"], SIGNAL[4])
        self.assertEqual(result["exit_time"], SIGNAL[-1])

    def test_missing_market_data_still_closes_as_expired(self):
        conn = make_connection()
        insert_signal(conn)
        result = evaluator.evaluate_signal(SIGNAL, [])

        evaluator.update_db(conn, result)
        row = conn.execute(
            """
            SELECT status, final_outcome, exit_time, exit_price, pnl_pct
            FROM signals WHERE id = ?
            """,
            (SIGNAL[0],),
        ).fetchone()

        self.assertEqual(
            row,
            ("CLOSED", "EXPIRED", SIGNAL[-1], None, None),
        )

    def test_invalid_candle_still_closes_as_expired(self):
        result = evaluator.evaluate_signal(
            SIGNAL,
            [{"time": "2026-07-06T10:30:00Z", "close": 101.0}],
        )

        self.assertEqual(result["final_outcome"], "EXPIRED")
        self.assertIsNone(result["exit_price"])


if __name__ == "__main__":
    unittest.main()
