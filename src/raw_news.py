"""Export one unclassified news CSV per Beijing calendar day from active and archived journals."""
import csv
import json
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from .date_utils import article_date, parse_published_datetime
from .storage import article_lines, canonicalize_url, is_better_article

# Explicit allowlist: classifier fields, summaries and future metadata stay out.
FIELDS = ("title", "source_name", "published_at", "url", "crawled_at", "content_status",
          "content", "content_chars", "content_issue", "content_extraction", "content_policy")


def verify_migration(stage, legacy, unique):
    """Only retire the previous exports if the daily files cover every URL."""
    limit = csv.field_size_limit(128 * 1024 * 1024)
    try:
        seen = set()
        for path in stage.glob("articles-*.csv"):
            with path.open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    key = canonicalize_url(row["url"])
                    if key in seen or key not in unique or row["content"] != (unique[key]["content"] or ""):
                        raise ValueError(f"日表重复或正文不一致：{path.name}")
                    seen.add(key)
        if seen != unique.keys():
            raise ValueError("未分类日表存在缺漏，保留原文件")
        for path in legacy:
            with path.open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    if canonicalize_url(row["url"]) not in seen:
                        raise ValueError(f"日表未覆盖原有记录：{path.name}")
        print(f"已核对 {len(seen)} 条日表记录和 {len(legacy)} 份旧表")
    finally:
        csv.field_size_limit(limit)


def export_raw(journal: Path):
    # Use the same identity and refresh rules as upsert_jsonl. Never derive raw
    # coverage from classification status or from the current daily CSV.
    unique = {}
    malformed = 0
    for line in article_lines(journal):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
            key = canonicalize_url(item.get("url") or "") if isinstance(item, dict) else ""
        except (ValueError, TypeError, AttributeError):
            key = ""
        if not key:
            malformed += 1
            continue
        if key not in unique or is_better_article(item, unique[key]):
            unique[key] = {field: item.get(field, "") for field in FIELDS}
    if malformed:
        print(f"::warning::历史记录中有 {malformed} 行无法解析或缺少链接，已跳过")
    if not unique:
        return 0

    groups = defaultdict(list)
    for row in unique.values():
        day = article_date(row)
        if not day:
            crawled = parse_published_datetime(row["crawled_at"])
            day = crawled.date() if crawled else None
        if not day:
            raise ValueError("无法确定新闻发布日期或抓取日期：" + row["url"])
        row["content_chars"] = len(row["content"] or "")
        groups[f"articles-{day.isoformat()}.csv"].append(row)

    root = journal.parent / "raw"
    root.mkdir(exist_ok=True)
    legacy = list(root.glob("未分类新闻总表.csv")) + list(root.glob("monthly/articles-????-??.csv"))
    legacy.extend(root.glob("monthly/articles-undated.csv"))
    with TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        for name, rows in groups.items():
            rows.sort(key=lambda r: (r["published_at"] or "", r["url"]), reverse=True)
            with (stage / name).open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
        if legacy:
            verify_migration(stage, legacy, unique)
        for name in groups:
            (stage / name).replace(root / name)
        for old in root.glob("articles-????-??-??.csv"):
            if old.name not in groups:
                old.unlink()
        for old in legacy:
            old.unlink()
        monthly = root / "monthly"
        if monthly.is_dir() and not any(monthly.iterdir()):
            monthly.rmdir()
    print(f"未分类新闻：{len(unique)} 条，日表 {len(groups)} 份")
    return len(unique)


if __name__ == "__main__":
    if not export_raw(Path("data/articles.jsonl")):
        raise SystemExit("未找到可汇总的新闻")
