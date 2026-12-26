import csv
import hashlib
import json
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from src.summary import week_bounds, weekly_evidence_complete, write_weekly_csv


def capture(root, day, rows):
    with (root / f"articles-{day}.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["url", "source_name", "published_at", "title"])
        writer.writerows((url, "feed", stamp, "article") for url, stamp in rows)


class WeeklyEvidenceTests(unittest.TestCase):
    def test_w49_and_w50_window_and_dedup_without_model(self):
        for week, sizes in [
            ("2026-W49", [130, 58, 226, 255, 243, 195, 263]),
            ("2026-W50", [156, 126, 242, 228, 258, 231, 231]),
        ]:
            with self.subTest(week=week), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                start, end = week_bounds(week)
                capture(root, start, [("outside", str(start - timedelta(days=1)))])
                for i, size in enumerate(sizes):
                    day = start + timedelta(days=i)
                    rows = [(f"{i}/{j}", str(day)) for j in range(size)]
                    if i == 6:
                        # Offset-aware publication just after midnight Beijing;
                        # duplicate capture and a blank publication must not inflate counts.
                        rows[0] = ("6/0", f"{day - timedelta(days=1)}T19:00:00+01:00")
                        rows += [rows[0], ("unknown", "")]
                    capture(root, day + timedelta(days=1), rows)
                result = write_weekly_csv(root, root / "weekly", start, end)
                with result.open(encoding="utf-8-sig", newline="") as handle:
                    rows = list(csv.DictReader(handle))
                self.assertEqual(len(rows), sum(sizes))
                last = [r for r in rows if r["url"] == "6/0"]
                self.assertEqual(len(last), 1)
                self.assertEqual(last[0]["published_at"], str(end))
                self.assertIn("+01:00", last[0]["published_at_original"])
                manifest = json.loads(result.with_suffix(".json").read_text())
                self.assertEqual(list(manifest["counts_by_publication_date"].values()), sizes)
                self.assertEqual(manifest["unattributed_rows"], 1)
                self.assertEqual(manifest["csv_sha256"], hashlib.sha256(result.read_bytes()).hexdigest())
                self.assertTrue(weekly_evidence_complete(result))

    def test_missing_adjacent_capture_is_pending_not_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            start, end = week_bounds("2026-W50")
            for n in range(7):
                capture(root, start + timedelta(days=n), [])
            result = write_weekly_csv(root, root / "weekly", start, end)
            self.assertFalse(result.exists())
            manifest = json.loads(result.with_suffix(".json").read_text())
            self.assertEqual(manifest["status"], "pending")
            self.assertEqual(manifest["missing_capture_files"], ["articles-2026-12-12.csv"])
            self.assertEqual(manifest["pending_publication_dates"], [str(end)])
            self.assertFalse(weekly_evidence_complete(result))
            capture(root, end + timedelta(days=1), [])
            write_weekly_csv(root, root / "weekly", start, end)
            self.assertTrue(weekly_evidence_complete(result))
            manifest = json.loads(result.with_suffix(".json").read_text())
            self.assertEqual(manifest["counts_by_publication_date"][str(end)], 0)
