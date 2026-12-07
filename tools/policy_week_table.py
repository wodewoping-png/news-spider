"""Build the reader-facing weekly policy table from daily policy CSV files."""
import argparse
import csv
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from src.reporting_week import previous_week
from openpyxl import Workbook


def build(root, start):
    if start.weekday() != 5:
        raise ValueError("week_start must be a Saturday")
    book = Workbook()
    sheet = book.active
    sheet.title = "政策新闻"
    coverage = book.create_sheet("每日覆盖")
    coverage.append(["日期", "每日清单", "入表条数"])
    seen = set()
    columns = ["发布日期", "渠道", "公告名称", "原文链接", "政策分类路径",
               *[f"政策第{i}级" for i in range(1, 6)], "政策分类状态", "政策分类依据"]
    sheet.append(columns)
    for n in range(7):
        day = (start + timedelta(days=n)).isoformat()
        path = root / day / "国内政策清单.csv"
        count = 0
        if path.is_file():
            with path.open(encoding="utf-8-sig", newline="") as f:
                rows = csv.DictReader(f)
                if not set(columns[:4]).issubset(rows.fieldnames or []):
                    raise ValueError(f"每日清单列不完整：{path}")
                for row in rows:
                    key = tuple(row[c] for c in ("发布日期", "渠道", "原文链接"))
                    if key in seen:
                        continue
                    seen.add(key)
                    sheet.append([row.get(c, "") for c in columns])
                    for cell in sheet[sheet.max_row]:
                        cell.data_type = "s"
                    if row["原文链接"].startswith(("https://", "http://")):
                        sheet.cell(sheet.max_row, 4).hyperlink = row["原文链接"]
                    count += 1
        coverage.append([day, "已归档" if path.is_file() else "缺少每日清单", count if path.is_file() else None])
    end = start + timedelta(days=6)
    for ws in book:
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
    for col, width in zip("ABCDEFGHIJKL", [15, 30, 82, 45, 45, 14, 20, 20, 24, 24, 16, 60]):
        sheet.column_dimensions[col].width = width
    coverage.column_dimensions["A"].width = 16
    coverage.column_dimensions["B"].width = 22
    folder = root / "weekly"
    folder.mkdir(exist_ok=True, parents=True)
    dest = folder / f"国内政策周汇总_{start}_{end}.xlsx"
    book.save(dest)
    return dest


if __name__ == "__main__":
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    p = argparse.ArgumentParser()
    p.add_argument("--week-start", type=date.fromisoformat, default=previous_week(today))
    p.add_argument("--output-dir", type=Path, default=Path("data/government_announcements"))
    args = p.parse_args()
    print(build(args.output_dir, args.week_start))
