"""site/data/jobs.json 으로 오늘의 블로그 글(HTML)을 만들어요.

    python build_post.py                 out/post_YYYYMMDD.html, out/post_YYYYMMDD.json(제목·검색 설명·글 주소·라벨)
    python build_post.py --mark-posted   글을 올린 뒤 실행: 오늘 소개한 공고를 '소개함'으로 기록

글에 들어가는 사실은 모두 jobs.json(=API 값 그대로)에서만 가져와요.
"""
import html
import json
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
KST = timezone(timedelta(hours=9))
SEARCH_URL = "https://byejun.github.io/gonggong-jobs/"
BLOG_NAME = "오늘의 공공일자리"
WEEK = "월화수목금토일"
SIDO_ORDER = ["서울", "경기", "인천", "강원", "충북", "충남", "대전", "세종", "전북", "전남광주",
              "경북", "대구", "경남", "부산", "울산", "제주", "국외"]

E = html.escape
BOX = "border:1px solid #d9dee5;border-radius:10px;padding:14px 16px;margin:12px 0;background:#fff"
BTN = ("display:inline-block;padding:9px 16px;border-radius:8px;background:#1f5fbf;color:#fff;"
       "text-decoration:none;font-weight:bold;font-size:16px")


def dday(end, today):
    if not end:
        return None
    return (date.fromisoformat(end) - today).days


def dday_text(d):
    if d is None:
        return "마감일은 원문 확인"
    return "오늘 마감" if d == 0 else f"마감 {d}일 남음"


def area_text(job):
    if not job["areas"]:
        return "원문 확인"
    return ", ".join(f"{s} {c}".strip() for s, c in job["areas"])


def card(job, today):
    d = dday(job["end"], today)
    urgent = d is not None and d <= 2
    pos = " · ".join(job["positions"]) or "원문 확인"
    tags = " ".join(f"#{t}" for t in job["tags"])
    return (f'<div class="gj"><p class="m">{E(job["inst"])} · {E(job["etype"])}{(" · " + E(tags)) if tags else ""}</p>'
            f'<p class="t">{E(job["title"])}</p><p>🏢 {E(job["org"])}</p><p>📍 근무지역: {E(area_text(job))}</p>'
            f'<p>👤 채용: {E(pos)}</p><p class="e{" u" if urgent else ""}">⏰ 마감 {E(job["end"] or "-")} ({dday_text(d)})</p>'
            f'<a class="b" href="{E(job["url"])}" target="_blank" rel="noopener">원문 공고 보기</a></div>')


# 글마다 한 번 넣는 꾸밈 (카드마다 반복하지 않아 글이 가벼워요)
SIDO_COLOR = {  # 지역마다 다른 색 (흰 글씨가 잘 보이는 진한 색)
    "서울": "#c62828", "경기": "#1565c0", "인천": "#00838f", "강원": "#2e7d32", "충북": "#6a1b9a",
    "충남": "#ad1457", "대전": "#4527a0", "세종": "#283593", "전북": "#bf360c", "전남광주": "#33691e",
    "경북": "#5d4037", "대구": "#827717", "경남": "#00695c", "부산": "#0d47a1", "울산": "#37474f",
    "제주": "#e65100", "국외": "#455a64",
}

STYLE = ("<style>.rg{background:var(--c);color:#fff!important;font-size:23px;padding:10px 16px;border-radius:10px;"
         "margin:32px 0 10px}.rg span{font-size:17px;background:rgba(255,255,255,.25);padding:2px 10px;"
         "border-radius:999px;margin-left:6px}.chips a{display:inline-block;color:#fff!important;"
         "text-decoration:none;font-weight:bold;padding:5px 12px;border-radius:999px;margin:4px 4px 0 0;font-size:16px}"
         ".top{text-align:right;font-size:15px;margin:4px 0 0}"
         ".gj{border:1px solid #d9dee5;border-left:6px solid var(--c,#1f5fbf);border-radius:10px;padding:12px 16px;margin:12px 0;background:#fff;"
         "font-size:17px;line-height:1.6}.gj p{margin:2px 0}.gj .m{font-size:14px;color:#555}"
         ".gj .t{font-size:19px;font-weight:bold;margin:4px 0}.gj .e{font-weight:bold}.gj .u{color:#c62828}"
         ".gj .b{display:inline-block;margin-top:8px;padding:9px 16px;border-radius:8px;background:#1f5fbf;"
         "color:#fff!important;text-decoration:none;font-weight:bold;font-size:16px}</style>")


def main():
    data = json.loads((ROOT / "site" / "data" / "jobs.json").read_text(encoding="utf-8"))
    today = datetime.now(KST).date()
    t8 = today.strftime("%Y%m%d")
    posted_path = ROOT / "data" / "posted.json"
    posted = set(json.loads(posted_path.read_text(encoding="utf-8"))) if posted_path.exists() else set()
    jobs = data["jobs"]

    # 어제·오늘 등록분 중 아직 소개하지 않은 공고 (하루 빠져도 다음 날 글에 들어가도록 2일)
    recent = (today - timedelta(days=2 if posted else 1)).isoformat()
    new = [j for j in jobs if j["id"] not in posted and j["reg"] >= recent]

    if "--mark-posted" in sys.argv:
        # 게시한 글과 같은 목록을 기록하도록, 오늘 만든 글의 공고 목록을 우선 사용
        made = ROOT / "out" / f"post_{t8}.ids.json"
        if made.exists():
            new = [{"id": i} for i in json.loads(made.read_text(encoding="utf-8"))]
        posted |= {j["id"] for j in new}
        posted &= {j["id"] for j in jobs} | {j["id"] for j in new}
        posted_path.write_text(json.dumps(sorted(posted)), encoding="utf-8")
        print(f"소개함으로 기록 {len(new)}건")
        return

    by_sido = defaultdict(list)
    for j in new:
        sidos = list(dict.fromkeys(s for s, _ in j["areas"])) or ["지역 원문 확인"]
        for s in sidos:
            by_sido[s].append(j)
    order = [s for s in SIDO_ORDER if s in by_sido] + [s for s in by_sido if s not in SIDO_ORDER]

    urgent = [j for j in jobs if (dday(j["end"], today) is not None and dday(j["end"], today) <= 2)]
    et = Counter(j["etype"] for j in new)
    head = f"{today.month}월 {today.day}일({WEEK[today.weekday()]}) 전국 공공기관 채용공고 새로 {len(new)}건"
    # 검색에 걸리도록 제목에 많이 나온 고용형태를 붙여요 (앞부분 날짜는 중복 게시 확인에 쓰이니 그대로 둬요)
    top_types = [k for k, _ in et.most_common() if k != "기타"][:3]
    title = f"{today.month}월 {today.day}일({WEEK[today.weekday()]}) 전국 공공기관 채용공고 {len(new)}건" + (f": {', '.join(top_types)}" if top_types else "")
    # 블로거 '검색 설명'은 150바이트(한글 약 50자)까지만 저장돼요
    desc = f"{today.month}월 {today.day}일 새로 올라온 전국 시군구청, 교육청, 공공기관 채용공고 {len(new)}건 지역별 정리."
    labels = ["공공일자리", "오늘의 채용공고"] + [s for s in order if s != "지역 원문 확인"]  # 지역 라벨: 블로그 안 지역별 모아보기
    multi = sum(len(by_sido[s]) for s in order) - len(new)
    multi_note = (f'<br>※ 근무지가 여러 지역인 공고는 해당 지역마다 실어서, 지역별 건수를 더하면 {len(new) + multi}건으로 '
                  f'새 공고 수({len(new)}건)보다 많아요.') if multi > 0 else ""

    parts = [STYLE + f"""<div style="font-size:17px;line-height:1.7;color:#222">
<div style="{BOX};background:#f3f7fd">
 <b>{E(head)}</b><br>
 시·군·구청, 교육청, 국가기관, 공공기관이 나라일터에 올린 채용공고 중 <b>지금 지원할 수 있는 공고</b>만 모았어요.<br>
 <span id="rlist">오늘 새 공고 (지역을 누르면 바로 이동):</span><br>
 <span class="chips">{''.join(f'<a href="#r{n}" style="background:{SIDO_COLOR.get(s, "#455a64")}">{E(s)} {len(by_sido[s])}</a>' for n, s in enumerate(order)) or '없음'}</span><br>
 고용형태: {' · '.join(f'{E(k)} {v}' for k, v in et.most_common()) or '-'}{multi_note}<br>
 전체 {data['count']}건을 지역·직종별로 찾으려면 → <a href="{SEARCH_URL}" target="_blank" rel="noopener"><b>공공일자리 검색 페이지</b></a>
</div>
<div style="{BOX};background:#fffbe6;font-size:15px">
 ⚠️ 급여, 근무시간, 자격요건, 제출서류는 기관마다 달라요. <b>지원 전에 꼭 '원문 공고 보기'로 확인</b>해 주세요.
 이 글은 {E(data['updated'])} 기준 자동 정리본이라 그 뒤 기관이 바꾼 내용은 반영되지 않았을 수 있어요.
</div>"""]
    for n, s in enumerate(order):
        c = SIDO_COLOR.get(s, "#455a64")
        parts.append(f'<div style="--c:{c}"><h2 id="r{n}" class="rg">📍 {E(s)} <span>{len(by_sido[s])}건</span></h2>')
        parts += [card(j, today) for j in sorted(by_sido[s], key=lambda j: j["end"] or "9999")]
        parts.append('<p class="top"><a href="#rlist">▲ 지역 목록으로</a></p></div>')
    if urgent:
        uc = Counter(s for j in urgent for s in dict.fromkeys(a[0] for a in j["areas"]))
        links = " · ".join(
            f'<a href="{SEARCH_URL}?sido={quote(s)}&due=3" target="_blank" rel="noopener">{E(s)} {uc[s]}건</a>'
            for s in SIDO_ORDER if s in uc)
        parts.append(f'<h2 style="font-size:22px;border-left:6px solid #c62828;padding-left:10px;margin-top:28px">곧 마감되는 공고 (오늘~2일 안, 전국 {len(urgent)}건)</h2>'
                     f'<div style="{BOX};font-size:17px">지역을 누르면 해당 지역의 마감 임박 공고만 볼 수 있어요.<br>{links}</div>')
    parts.append(f"""<div style="{BOX};font-size:14px;color:#555;background:#f7f7f7">
 출처: {E(data['source'])} · 공공데이터 이용허락범위 제한 없음<br>
 {BLOG_NAME}는 개인이 운영하는 정보 모음이며 인사혁신처·각 채용기관과 관련이 없어요.
 공고의 정확한 내용과 접수는 반드시 해당 기관의 원문 공고를 따라 주세요.
</div></div>""")

    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    (out / f"post_{t8}.html").write_text("\n".join(parts), encoding="utf-8")
    (out / f"post_{t8}.ids.json").write_text(json.dumps([j["id"] for j in new]), encoding="utf-8")
    (out / f"post_{t8}.json").write_text(json.dumps({"title": title, "description": desc, "permalink": f"public-jobs-{today.isoformat()}", "labels": labels, "new": len(new), "urgent": len(urgent)}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"제목: {title}\n라벨: {labels}\n새 공고 {len(new)}건, 마감 임박 {len(urgent)}건 → out/post_{t8}.html")


if __name__ == "__main__":
    main()
