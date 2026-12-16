"""Track new national standards from the official catalogue's public search table."""
import csv
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
from lxml import html

from .reporting_week import previous_week

BASE = "https://openstd.samr.gov.cn/bzgk/std/std_list"
FIELDS = ["标准号", "标准名称", "发布日期", "实施日期", "类别", "状态", "语种", "首次记录日期", "官方查询链接"]
SORT = {"p.p1": 0, "p.p90": "circulation_date", "p.p91": "desc"}


def parse(page):
    doc = html.fromstring(page)
    for table in doc.xpath("//table"):
        names = []
        rows = []
        for tr in table.xpath(".//tr"):
            cells = [" ".join(c.text_content().split()) for c in tr.xpath("./th|./td")]
            if set(FIELDS[:6]).issubset(cells):
                names = cells
            elif names and cells and cells[0].isdigit():
                row = dict(zip(names, cells))
                date.fromisoformat(row["发布日期"])
                if not row["标准号"] or not row["标准名称"]:
                    raise ValueError("标准号或名称为空")
                rows.append(row)
        if rows:
            return rows
    raise ValueError("未识别到官方标准表格")


def collect(fetch, today):
    cutoff = today - timedelta(days=45)
    found, pages = {}, set()
    last = date.max
    for n in range(1, 201):
        url = BASE + "?" + urlencode({**SORT, "page": n, "pageSize": 50})
        rows = parse(fetch(url))
        signature = tuple((r["标准号"], r.get("语种", "")) for r in rows)
        if signature in pages:
            raise ValueError("分页重复，本次结果未写入")
        pages.add(signature)
        for row in rows:
            published = date.fromisoformat(row["发布日期"])
            if published > last:
                raise ValueError("列表未按发布日期降序")
            last = published
            if published < cutoff:
                return found
            key = row["标准号"], row.get("语种", "")
            found[key] = {f: row.get(f, "") for f in FIELDS}
            found[key].update(首次记录日期=today.isoformat(), 官方查询链接=BASE+"?"+urlencode({**SORT, "p.p2": key[0]}))
    raise RuntimeError("未翻完回查区间")


def save(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    old = {}
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as f:
            old = {(r["标准号"], r["语种"]): r for r in csv.DictReader(f)}
    for k, row in records.items():
        if k in old:
            row["首次记录日期"] = old[k]["首次记录日期"]
        old[k] = row
    rows = sorted(old.values(), key=lambda r: (r["发布日期"], r["标准号"], r["语种"]), reverse=True)
    by_period = defaultdict(list)
    for row in rows:
        day = date.fromisoformat(row["发布日期"])
        start = previous_week(day + timedelta(days=7))
        end = start + timedelta(days=6)
        iso = end.isocalendar()
        by_period[f"monthly/标准动态_{day:%Y-%m}.csv"].append(row)
        by_period[f"weekly/标准动态_{iso.year}-W{iso.week:02d}_{start}_{end}.csv"].append(row)

    write_table(path, rows)
    for relative, group in by_period.items():
        write_table(path.parent / relative, group)
    # A corrected publication date can move the last record out of a period.
    for pattern in ("monthly/标准动态_????-??.csv", "weekly/标准动态_????-W??_????-??-??_????-??-??.csv"):
        for existing in path.parent.glob(pattern):
            if existing.relative_to(path.parent).as_posix() not in by_period:
                existing.unlink()
    print(f"国家标准 {len(rows)} 条，生成 {len(by_period)} 份分表")


def write_table(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


if __name__ == "__main__":
    from src.http_client import HttpClient
    client = HttpClient()
    def fetch(url):
        result = client.get(url, allow_non_html=False)
        if not result:
            raise RuntimeError(client.last_failure_reason or "标准目录读取失败")
        return result.text
    save(Path("data/standards/标准动态.csv"), collect(fetch, datetime.now(ZoneInfo("Asia/Shanghai")).date()))
