"""매일 블로그 글 게시 준비 (예약 작업이 먼저 실행).

1. GitHub에서 최신 데이터 받기 (매일 06:30 GitHub이 갱신)
2. 오늘 데이터가 아니면 이 PC에서 직접 수집
3. 오늘 글 만들기 → site/posts/post_YYYYMMDD.txt 로 올리고 배포될 때까지 기다리기
4. 마지막 줄에 결과를 JSON 으로 출력 (예약 작업이 읽어서 블로거에 게시)

    python prepare_post.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GIT = r"C:\Program Files\Git\cmd\git.exe"
PAGES = "https://byejun.github.io/gonggong-jobs/posts/"
KST = timezone(timedelta(hours=9))
os.environ["GCM_INTERACTIVE"] = "never"


def run(*cmd):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(f"$ {' '.join(cmd[-3:])}\n{r.stdout[-1500:]}{r.stderr[-800:]}", flush=True)
    return r.returncode


def result(**kw):
    print("RESULT " + json.dumps(kw, ensure_ascii=False))
    sys.exit(0 if kw.get("ok") else 1)


def main():
    today = datetime.now(KST).date()
    t8 = today.strftime("%Y%m%d")
    run(GIT, "pull", "-q", "--rebase", "origin", "main")

    data = json.loads((ROOT / "site/data/jobs.json").read_text(encoding="utf-8"))
    if not data["updated"].startswith(today.isoformat()):
        print("GitHub 자동 수집이 오늘 데이터가 아니어서 이 PC에서 직접 수집해요", flush=True)
        if run(sys.executable, "-u", "collect.py") != 0:
            result(ok=False, reason="공고 수집 실패(공공데이터포털 접속 문제)")

    if run(sys.executable, "build_post.py") != 0:
        result(ok=False, reason="글 만들기 실패")
    meta = json.loads((ROOT / f"out/post_{t8}.json").read_text(encoding="utf-8"))
    if meta["new"] == 0:
        result(ok=True, skip=True, reason="오늘 새로 올라온 공고가 없어요")

    posts = ROOT / "site/posts"
    posts.mkdir(exist_ok=True)
    body = (ROOT / f"out/post_{t8}.html").read_text(encoding="utf-8")
    shutil.copy(ROOT / f"out/post_{t8}.html", posts / f"post_{t8}.txt")
    for old in posts.glob("post_*.txt"):  # 14일 지난 전달용 파일 정리
        if old.stem[5:] < (today - timedelta(days=14)).strftime("%Y%m%d"):
            old.unlink()
    run(GIT, "add", "-A", "site", "data/detail_cache.json")
    run(GIT, "commit", "-q", "-m", f"{today} 글 준비")
    if run(GIT, "push", "-q", "origin", "main") != 0:
        result(ok=False, reason="GitHub 올리기 실패")

    url = f"{PAGES}post_{t8}.txt"
    for _ in range(40):  # 배포 기다리기 (최대 약 10분)
        try:
            with urllib.request.urlopen(f"{url}?t={time.time()}", timeout=20) as r:
                if r.read().decode("utf-8") == body:
                    result(ok=True, skip=False, title=meta["title"], labels=meta["labels"],
                           new=meta["new"], body_url=url, body_len=len(body))
        except OSError:
            pass
        time.sleep(15)
    result(ok=False, reason="검색 페이지 배포가 10분 안에 끝나지 않았어요")


if __name__ == "__main__":
    main()
