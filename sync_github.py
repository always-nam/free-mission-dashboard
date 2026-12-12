# -*- coding: utf-8 -*-
r"""
매일 아침 수집 후 비공개 GitHub 저장소 자동 동기화 스크립트
"""
import subprocess
from datetime import datetime
from pathlib import Path

REPO_DIR = Path(r"e:\연금\무료이벤트_관리")


def run_git(args):
    return subprocess.run(["git"] + args, cwd=REPO_DIR, capture_output=True, text=True, encoding="utf-8", errors="ignore")


def main():
    run_git(["add", "index.html", "events_data.json", "attendance_log.json", "무료이벤트_목록.csv", "collect_events.py", "collect_high_value.py", "chrome9222_attendance.py", ".gitignore", "sync_github.py"])
    st = run_git(["status", "--porcelain"])
    if not st.stdout.strip():
        print("NO_CHANGES")
        return
    msg = f"auto: update mission dashboard ({datetime.now().strftime('%Y-%m-%d %H:%M')})"
    c = run_git(["commit", "-m", msg])
    if c.returncode != 0:
        print("COMMIT_ERR:", c.stderr)
        return
    p = run_git(["push", "origin", "main"])
    if p.returncode == 0:
        print("PUSH_OK:", msg)
    else:
        print("PUSH_ERR:", p.stderr)


if __name__ == "__main__":
    main()
