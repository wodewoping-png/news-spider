"""Plan explicit Beijing publication dates and recover gaps in daily policy archives."""
import csv
import json
import os
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("data/government_announcements")
WINDOW = 14
MAX_GAPS = 2
MAX_TRIES = 3


def complete(root, day):
    folder = root / str(day)
    try:
        index = json.loads((folder / "索引.json").read_text(encoding="utf-8"))
        if index["target_date"] != str(day) or not any(
            s.get("status", "").startswith(("ok", "partial")) or s.get("notices")
            for s in index["sources"]
        ):
            return False
        for name in ("国内政策清单", "统计数据清单", "事故通报清单"):
            with (folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
                if not {"公告名称", "发布日期", "原文链接"}.issubset(next(csv.reader(f), [])):
                    return False
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def plan(root, today, history, manual=None):
    if manual:
        day = date.fromisoformat(manual)
        if day >= today:
            raise ValueError("只能补抓已结束的北京时间日期")
        return [day]
    yesterday = today - timedelta(days=1)
    gaps = [yesterday - timedelta(days=i) for i in range(WINDOW - 1, 0, -1)]
    def due(d):
        attempts = history.get(str(d), [])
        return len(attempts) < MAX_TRIES and str(today) not in attempts
    return [d for d in gaps if not complete(root, d) and due(d)][:MAX_GAPS] + (
        [yesterday] if not complete(root, yesterday) and due(yesterday) else []
    )


def main():
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    ROOT.mkdir(parents=True, exist_ok=True)
    state = ROOT / "补抓记录.json"
    history = json.loads(state.read_text()) if state.exists() else {}
    days = plan(ROOT, today, history, os.environ.get("TARGET_DATE"))
    issues, weeks, lines = [], set(), []
    for day in days:
        # Stage each run so an interrupted crawl cannot destroy an existing archive.
        with tempfile.TemporaryDirectory(dir=ROOT.parent) as tmp:
            stage = Path(tmp)
            args = [sys.executable, "-m", "src.government_archive", "--target-date", str(day),
                    "--output-dir", str(stage), "--sources", "sources.xlsx"]
            if day == today - timedelta(days=1):
                args.append("--check-pending")
            rc = subprocess.run(args).returncode
            dest = ROOT / str(day)
            if complete(stage, day) and not dest.exists():
                (stage / str(day)).rename(dest)
                history.pop(str(day), None)
            elif complete(stage, day) and not complete(ROOT, day):
                # Preserve the old directory if it has recoverable files.
                backup = ROOT / "修复前备份" / str(day)
                backup.parent.mkdir(exist_ok=True)
                if backup.exists():
                    raise RuntimeError(f"已有备份，请检查 {backup}")
                dest.rename(backup)
                try:
                    (stage / str(day)).rename(dest)
                except BaseException:
                    backup.rename(dest)
                    raise
                history.pop(str(day), None)
            elif dest.exists() and complete(ROOT, day):
                lines.append(f"{day}: 已有有效归档，未覆盖")
                continue
            else:
                attempts = history.setdefault(str(day), [])
                if str(today) not in attempts:
                    attempts.append(str(today))
                issues.append(str(day))
                lines.append(f"{day}: 未生成有效归档，已尝试 {len(attempts)} 天")
                continue
            week = day - timedelta(days=(day.weekday() - 5) % 7)
            if week + timedelta(days=7) <= today:
                weeks.add(week)
            index = json.loads((dest / "索引.json").read_text())
            bad = [s["source"] + ":" + s["status"] for s in index["sources"]
                   if s["status"] not in {"ok", "robots_hold"}]
            lines.append(f"{day}: 已归档；异常渠道 {len(bad)} 个" + ("：" + "、".join(bad) if bad else ""))
            if rc:
                issues.append(str(day))
    state.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n")
    for start in sorted(weeks):
        for module in ("tools.policy_week_table", "src.government_weekly"):
            rc = subprocess.run([sys.executable, "-m", module, "--week-start", str(start)]).returncode
            if rc:
                issues.append(f"{start} {module}")
    for d, attempts in history.items():
        if len(attempts) >= MAX_TRIES:
            lines.append(f"{d}: 已达到自动补抓上限，可手动指定 target_date 重试")
            issues.append(d)
    msg = "\n\n".join(lines or ["近期无待归档日期"])
    print(msg)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            print(msg, file=f)
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
