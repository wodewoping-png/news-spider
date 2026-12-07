import csv
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from src.policy_recovery import complete, plan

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

    def test_zero_notices_requires_successful_listing_and_all_daily_files(self):
        day = date(2026, 11, 30)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / str(day)
            folder.mkdir()
            for filename in ("国内政策清单.csv", "统计数据清单.csv", "事故通报清单.csv"):
                with (folder / filename).open("w", encoding="utf-8-sig", newline="") as f:
                    csv.writer(f).writerow(["公告名称", "发布日期", "原文链接"])
            def write_index(status):
                (folder / "索引.json").write_text(json.dumps({
                    "target_date": str(day), "sources": [{"status": status, "notices": []}]
                }), encoding="utf-8")
            write_index("listing_failed")
            self.assertFalse(complete(root, day))
            write_index("ok")
            self.assertTrue(complete(root, day))
            (folder / "国内政策清单.csv").unlink()
            self.assertFalse(complete(root, day))
