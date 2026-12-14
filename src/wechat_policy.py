"""Supplement existing Beijing policy archives from the public daily CSV repository."""
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit
from zoneinfo import ZoneInfo

from .policy_recovery import ROOT, WINDOW, complete

TZ = ZoneInfo("Asia/Shanghai")
UPSTREAM = "wodewoping-png/wechat-daily-news-csv"
AGENCIES = {
    "ndrc.gov.cn": ("国家发展改革委", {"发改委", "国家发改委", "国家发展改革委", "国家发展和改革委员会", "中华人民共和国国家发展和改革委员会"}),
    "sasac.gov.cn": ("国务院国资委", {"国资委", "国务院国资委", "国资小新", "国务院国有资产监督管理委员会"}),
}
SECTIONS = ("/xxgk/zcfb/", "/xxgk/jd/", "/n2588035/n2588320/n2588335/", "/n2588035/n2588320/n2588340/")
POLICY = re.compile("印发|发布《|通知|公告|通告|办法|细则|条例|规定|规划|行动方案|意见|政策解读|答记者问|年第.{1,6}号令|标准|指导目录|实施方案")
ACTIVITY = re.compile("召开.*会议|出席|会见|赴.{0,15}调研|主持召开|领导动态|学习贯彻.*精神")


def channel(row):
    link = urlsplit(row["url"].strip())
    if link.scheme not in ("https", "http") or link.username is not None:
        return None
    host = link.hostname
    title = row["title"].strip()
    if not title or title.startswith(("=", "+", "-", "@")) or ACTIVITY.search(title):
        return None
    account = (row["account_name"].strip() or row.get("source", "").strip()).split("_", 1)[0]
    for domain, (name, aliases) in AGENCIES.items():
        official = host in {domain, "www." + domain}
        wechat = host == "mp.weixin.qq.com" and link.path.startswith("/s") and account in aliases
        if official and link.path.startswith(SECTIONS) or (official or wechat) and POLICY.search(title):
            return name + "—微信CSV补充"
    return None


def keys(url, title, day):
    link = urlsplit(url)
    query = tuple(sorted((k, v) for k, v in parse_qsl(link.query)
                         if not k.startswith("utm_") and k not in {"from", "scene", "clicktime", "isappinstalled"}))
    normalized = "".join(unicodedata.normalize("NFKC", title).split())
    return ((link.hostname or "").removeprefix("www."), link.path.rstrip("/"), query), (str(day), normalized)


def read_source(path, start, end, revision):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"title", "url", "account_name", "publish_time", "clean_text"} <= set(reader.fieldnames or []):
            raise ValueError(f"{path}: 缺少必需列")
        for row in reader:
            source = channel(row)
            if not source:
                continue
            stamp = datetime.fromisoformat(row["publish_time"].strip())
            day = (stamp.astimezone(TZ) if stamp.tzinfo else stamp).date()
            if start <= day < end:
                yield day, source, row, f"https://github.com/{UPSTREAM}/blob/{revision}/csv/{path.name}"


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def as_row(source, notice):
    matches = notice.get("policy_classifications") or []
    return {"渠道": source, "发布日期": notice["published_at"], "公告名称": notice["title"],
            "原文链接": notice["url"], "正文状态": notice["content_status"], "公告文件夹": notice["folder"],
            "附件文件夹": notice["attachment_folder"], "附件状态": "CSV未提供附件",
            "政策分类路径": notice.get("policy_primary_path", ""),
            **{f"政策第{i}级": notice.get(f"policy_level_{i}", "") for i in range(1, 6)},
            "政策分类状态": notice["policy_classification_status"],
            "政策分类依据": (matches or [{}])[0].get("reason", ""),
            "政策分类明细": json.dumps(matches, ensure_ascii=False)}


def append_day(folder, day, records, classify):
    index_path = folder / "索引.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    listing = folder / "国内政策清单.csv"
    with listing.open(encoding="utf-8-sig", newline="") as stream:
        fields = next(csv.reader(stream))
    reports = {}
    for source, row, origin in records:
        title, url = row["title"].strip(), row["url"].strip()
        body = row["clean_text"].strip()
        slug = re.sub(r'[^\w《》-]', '_', title)[:52] + "_" + hashlib.sha256(url.encode()).hexdigest()[:12]
        relative = Path(source) / slug
        notice = {"title": title, "url": url, "published_at": str(day),
                  "listing_note": origin, "upstream_account": row["account_name"],
                  "folder": str(Path("政策正文") / relative), "attachment_folder": str(Path("附件") / relative),
                  "content_status": "csv_text" if body else "link_only", "attachments": [], "errors": []}
        dest = folder / notice["folder"]
        dest.mkdir(parents=True, exist_ok=True)
        if body:
            (dest / "正文.txt").write_text(body + "\n", encoding="utf-8")
        reports.setdefault(source, {"source": source, "status": "ok", "notices": [], "errors": []})["notices"].append(notice)
    classify(list(reports.values()), folder)
    existing = {s["source"]: s for s in index["sources"]}
    with listing.open("a", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        for source, report in reports.items():
            for notice in report["notices"]:
                write_json(folder / notice["folder"] / "公告.json", notice)
                writer.writerow(as_row(source, notice))
            if source in existing:
                existing[source]["notices"].extend(report["notices"])
                report = existing[source]
            else:
                index["sources"].append(report)
            report["listing_count"] = len(report["notices"])
    write_json(index_path, index)


def sync(root, days, candidates, classify):
    seen = set()
    for day in days:
        listing = root / str(day) / "国内政策清单.csv"
        if listing.is_file():
            with listing.open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    seen.update(keys(row["原文链接"], row["公告名称"], day))
    added = defaultdict(list)
    for day, source, row, origin in candidates:
        identity = keys(row["url"].strip(), row["title"], day)
        if seen.intersection(identity):
            continue
        if not complete(root, day):
            print(f"::warning::{day} 官网日档不完整，待补抓后再合并")
            continue
        seen.update(identity)
        added[day].append((source, row, origin))
    for day, records in added.items():
        append_day(root / str(day), day, records, classify)
        print(f"{day} 新增 {len(records)} 条")
    return added


def checkout_csv(repo, days):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()
    revision = git("rev-parse", "HEAD")
    available = set(git("ls-tree", "--name-only", "HEAD:csv").splitlines())
    paths = [f"csv/{d}.csv" for d in days if f"{d}.csv" in available]
    if not paths:
        raise RuntimeError("上游时间窗口内无 CSV")
    git("checkout", "HEAD", "--", *paths)
    print(f"上游 {revision}，读取 {len(paths)} 份日报，最新 {paths[-1]}")
    return revision, [repo / path for path in paths]


def main():
    from .government_weekly import build_week
    from .policy_classifier import ZAIPolicyClassifier, classify_policy_archive
    from tools.policy_week_table import build

    today = datetime.now(TZ).date()
    end = date.fromisoformat(os.environ.get("END_DATE") or str(today - timedelta(days=1))) + timedelta(days=1)
    if end > today:
        raise ValueError("仅同步已结束的北京时间日期")
    days = [end - timedelta(days=i) for i in range(WINDOW, 0, -1)]
    revision, files = checkout_csv(Path(sys.argv[1]), days)
    csv.field_size_limit(8 * 1024 * 1024)
    candidates = [item for path in files for item in read_source(path, days[0], end, revision)]
    classifier = ZAIPolicyClassifier.from_environment()
    added = sync(ROOT, days, candidates, lambda reports, folder: classify_policy_archive(reports, folder, classifier))
    print(f"候选 {len(candidates)}，新增 {sum(map(len, added.values()))}")
    for week in sorted({d - timedelta(days=(d.weekday() - 5) % 7) for d in added}):
        if week + timedelta(days=7) <= today:
            _, summary = build_week(ROOT, week)
            build(ROOT, week)
            print(f"{week} 周表 {summary['policy_count']} 条")
            if summary["missing_days"] or summary["missing_files"]:
                print(f"::warning::{week} 周档仍有缺失：{summary['missing_days']} {summary['missing_files']}")


if __name__ == "__main__":
    main()
