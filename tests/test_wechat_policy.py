from contextlib import redirect_stdout
from io import StringIO
import csv
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from src.wechat_policy import channel, read_source, sync


class SupplementTest(unittest.TestCase):
    def test_select_agency(self):
        row = dict(title="关于印发管理办法的通知", account_name="媒体", url="http://www.sasac.gov.cn/a")
        self.assertIn("国务院国资委", channel(row))
        self.assertIsNone(channel(dict(row, title="召开会议研究管理办法")))
        self.assertIsNone(channel(dict(row, url="https://www.ndrc.gov.cn.example.org/a")))
        row.update(url="https://mp.weixin.qq.com/s/abc")
        self.assertIsNone(channel(row))
        self.assertIn("国务院国资委", channel(dict(row, account_name="国资小新")))
        self.assertIsNone(channel(dict(row, account_name="地方国资委")))
        self.assertIn("国家发展改革委", channel(dict(row, account_name="发改委_文件库")))

    def test_late_arrival_and_replay(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()) as output:
            root = Path(tmp)
            day = date(2026, 12, 4)
            src = root / "2026-12-05.csv"
            src.write_text("title,account_name,url,clean_text,publish_time\n"
                           "印发办法,发改委,http://www.ndrc.gov.cn/a?utm_source=x,原文,2026-12-03T16:30:00Z\n"
                           "印发办法,发改委,https://www.ndrc.gov.cn/b,转载,2026-12-04\n"
                           "办法答记者问,发改委,https://www.ndrc.gov.cn/c,解读,2026-12-04\n",
                           encoding="utf-8-sig")
            rows = list(read_source(src, day, date(2026, 12, 6), "abc"))
            self.assertEqual(len(rows), 3)
            self.assertFalse(sync(root, [day], rows, None))
            folder = root / str(day)
            self.assertIn('官网日档不完整', output.getvalue())
            self.assertFalse(folder.exists())
            folder.mkdir()
            index = folder / "索引.json"
            index.write_text(json.dumps({"target_date": str(day), "sources": [{"status": "ok", "source": "官网"}]}))
            for name in ("统计数据清单", "事故通报清单"):
                (folder / (name + ".csv")).write_text("发布日期,公告名称,原文链接\n")
            listing = folder / "国内政策清单.csv"
            listing.write_text("渠道,发布日期,公告名称,原文链接,正文状态,公告文件夹,附件文件夹,附件下载,附件状态,"
                               "政策分类路径,政策第1级,政策第2级,政策第3级,政策第4级,政策第5级,政策分类状态,政策分类依据,政策分类明细\n"
                               "官网,2026-12-04,印发办法,https://ndrc.gov.cn/a\n", encoding="utf-8-sig")

            def classify(reports, dest):
                for report in reports:
                    for n in report["notices"]:
                        n.update(policy_classification_status="classified", policy_level_1="政策")

            self.assertEqual(len(sync(root, [day], rows, classify)[day]), 1)
            self.assertFalse(sync(root, [day], rows, classify))
            with listing.open(encoding="utf-8-sig") as f:
                result = list(csv.DictReader(f))
            self.assertEqual(len(result), 2)
            self.assertEqual(result[-1]["政策第1级"], "政策")
            item = json.loads(index.read_text())["sources"][-1]["notices"][0]
            self.assertEqual(item["url"], result[-1]["原文链接"])
            self.assertEqual((folder / item["folder"] / "正文.txt").read_text().strip(), "解读")
            self.assertIn("2026-12-05.csv", item["listing_note"])
