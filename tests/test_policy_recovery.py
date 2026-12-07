import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from src.policy_recovery import plan

class PolicyCalendarTests(unittest.TestCase):
    def test_delayed_past_midnight_keeps_both_dates(self):
        with patch("src.policy_recovery.complete", side_effect=lambda r,d: d < date(2026,11,30)):
            self.assertEqual(plan(Path("."), date(2026,12,2), {}), [date(2026,11,30), date(2026,12,1)])

    def test_stopped_gap_does_not_block_daily_or_manual(self):
        d = date(2026,11,30)
        hist = {str(d): ["2026-12-01", "2026-12-02", "2026-12-03"]}
        with patch("src.policy_recovery.complete", side_effect=lambda r,x: x != d):
            self.assertEqual(plan(Path("."), date(2026,12,7), hist), [])
            self.assertEqual(plan(Path("."), date(2026,12,7), hist, str(d)), [d])
