"""Build the unclassified news catalogue from active and archived journals."""
import csv
import json
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from .date_utils import article_date, parse_published_datetime
from .storage import article_lines, canonicalize_url, is_better_article

# Explicit allowlist: classifier fields, summaries and future metadata stay out.
INDEX = ("title", "source_name", "published_at", "url", "crawled_at", "content_status",
         "content_chars", "content_file")
DETAIL = INDEX[:6] + ("content", "content_issue", "content_extraction", "content_policy")
MASTER = "未分类新闻总表.csv"


def write_table(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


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
            unique[key] = {field: item.get(field, "") for field in DETAIL}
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
        month = day.strftime("%Y-%m") if day else "undated"
        row["content_chars"] = len(row["content"] or "")
        row["content_file"] = f"monthly/articles-{month}.csv"
        groups[row["content_file"]].append(row)

    root = journal.parent / "raw"
    root.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        ordered = []
        for name in sorted(groups, reverse=True):
            rows = sorted(groups[name], key=lambda r: (r["published_at"] or "", r["url"]), reverse=True)
            write_table(stage / name, DETAIL, rows)
            ordered.extend(rows)
        write_table(stage / MASTER, INDEX, ordered)
        (root / "monthly").mkdir(exist_ok=True)
        for name in [*groups, MASTER]:
            (stage / name).replace(root / name)
        for pattern in ("articles-????-??.csv", "articles-undated.csv"):
            for old in (root / "monthly").glob(pattern):
                if old.relative_to(root).as_posix() not in groups:
                    old.unlink()
    print(f"未分类新闻总表：{len(unique)} 条，正文分表 {len(groups)} 份")
    return len(unique)


if __name__ == "__main__":
    if not export_raw(Path("data/articles.jsonl")):
        raise SystemExit("未找到可汇总的新闻")
