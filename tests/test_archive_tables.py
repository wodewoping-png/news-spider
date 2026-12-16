import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.raw_news import export_raw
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
            raw = root / "raw"
            (raw / "monthly").mkdir(parents=True)
            master = raw / "未分类新闻总表.csv"
            master.write_text("url\nhttps://example.com/a\nhttps://example.com/b\n")
            (raw / "monthly/articles-2026-11.csv").write_text("url\nhttps://example.com/b\n")
            self.assertEqual(export_raw(journal), 2)
            self.assertEqual(sorted(p.name for p in raw.iterdir()),
                             ["articles-2026-11-05.csv", "articles-2026-12-01.csv"])
            first = read(raw / "articles-2026-11-05.csv")
            second = read(raw / "articles-2026-12-01.csv")
            self.assertEqual(first[0]["published_at"], "")
            self.assertEqual(second[0]["content"], recent["content"])
            self.assertEqual(int(second[0]["content_chars"]), len(recent["content"]))
            for record in first + second:
                self.assertFalse(any(k.startswith(("industry_", "policy_")) for k in record))
                self.assertNotIn("content_file", record)
            self.assertEqual(export_raw(journal), 2)
            self.assertEqual(read(raw / "articles-2026-12-01.csv"), second)

            # A date correction must move the entry, not leave it in both days.
            other.update(published_at="2026-12-01")
            journal.write_text("".join(json.dumps(r) + "\n" for r in [recent, other]))
            self.assertEqual(export_raw(journal), 2)
            self.assertFalse((raw / "articles-2026-11-05.csv").exists())
            self.assertEqual(len(read(raw / "articles-2026-12-01.csv")), 2)

    def test_partial_journal_keeps_legacy_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "raw").mkdir()
            master = root / "raw/未分类新闻总表.csv"
            master.write_text("url\nhttps://example.com/missing\n")
            journal = root / "articles.jsonl"
            journal.write_text(json.dumps({"url": "https://example.com/a", "published_at": "2026-12-15"}))
            with self.assertRaisesRegex(ValueError, "未覆盖"):
                export_raw(journal)
            self.assertEqual(list(master.parent.iterdir()), [master])
