import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.raw_news import export_raw, MASTER
from src.standards import save


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class ArchiveTablesTest(unittest.TestCase):
    def test_saturday_and_year_boundary_and_correction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            master = root / "标准动态.csv"

            def row(day, number, first="2027-01-03"):
                return {"标准号": number, "语种": "", "发布日期": day, "首次记录日期": first}

            save(master, {("a", ""): row("2026-12-31", "a"), ("b", ""): row("2027-01-01", "b"),
                          ("c", ""): row("2027-01-02", "c")})
            week = root / "weekly/标准动态_2026-W53_2026-12-26_2027-01-01.csv"
            self.assertEqual([r["标准号"] for r in read(week)], ["b", "a"])
            self.assertEqual(len(read(root / "monthly/标准动态_2027-01.csv")), 2)
            save(master, {("c", ""): row("2027-01-01", "c", "2027-01-04")})
            self.assertEqual(list((root / "weekly").glob("*.csv")), [week])
            self.assertEqual(len(read(week)), 3)
            self.assertEqual(read(week)[0]["首次记录日期"], "2027-01-03")

    def test_archive_refresh_and_no_classification_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "archive"
            folder.mkdir()
            journal = root / "articles.jsonl"
            archived = {"url": "https://example.com/a", "content_status": "incomplete",
                        "title": "a", "published_at": "2026-11-30T16:30:00Z", "content": "short"}
            (folder / "articles-2026-W49.jsonl").write_text(json.dumps(archived) + "\n")
            recent = dict(archived, url=archived["url"] + "?utm_source=feed", content_status="full",
                          content="longer,\ntext", industry_primary_path="行业分类", policy_level_1="政策")
            other = {"url": "https://example.com/b", "title": "b", "crawled_at": "2026-11-05",
                     "policy_classification_status": "error"}
            journal.write_text("".join(json.dumps(r) + "\n" for r in [recent, other]))
            self.assertEqual(export_raw(journal), 2)
            raw = root / "raw"
            summary = read(raw / MASTER)
            self.assertEqual(len(summary), 2)
            self.assertEqual(summary[0]["content_file"], "monthly/articles-2026-12.csv")
            self.assertEqual(summary[1]["published_at"], "")
            detail = read(raw / summary[0]["content_file"])
            self.assertEqual(detail[0]["content"], recent["content"])
            for record in [summary[0], detail[0]]:
                self.assertFalse(any(k.startswith(("industry_", "policy_")) for k in record))
            self.assertEqual(export_raw(journal), 2)
            self.assertEqual(read(raw / MASTER), summary)
