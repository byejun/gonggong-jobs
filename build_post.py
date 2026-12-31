"""site/data/jobs.json 으로 오늘의 블로그 글(HTML)을 만들어요.

    python build_post.py                 out/post_YYYYMMDD.html, out/post_YYYYMMDD.json(제목·검색 설명·글 주소·라벨)
    python build_post.py --mark-posted   글을 올린 뒤 실행: 오늘 소개한 공고를 '소개함'으로 기록

글에 들어가는 사실은 모두 jobs.json(=API 값 그대로)에서만 가져와요.
"""
import html
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KST = timezone(timedelta(hours=9))
SEARCH_URL = "https://byejun.github.io/gonggong-jobs/"
BLOG_NAME = "오늘의 공공일자리"
WEEK = "월화수목금토일"
SIDO_ORDER = ["서울", "경기", "인천", "강원", "충북", "충남", "대전", "세종", "전북", "전남광주",
              "경북", "대구", "경남", "부산", "울산", "제주", "국외"]

E = html.escape
TEACHER = re.compile(r"교원|교사|강사")  # collect.py 의 '교사·강사' 분류와 같은 기준

# 제목에 넣을 직종: 공고 제목·채용직급에 그 단어가 그대로 있을 때만 써요 (같은 건수면 위에서부터)
ROLES = [
    ("집배원", r"집배원"), ("소포원", r"소포원"), ("조리실무사", r"조리실무사"), ("조리원", r"(?<!산후)조리원"),
    ("환경미화원", r"환경미화원"), ("청사미화원", r"청사미화원"), ("사무보조", r"사무\s?보조"), ("행정실무사", r"행정실무사"),
    ("시설관리", r"시설관리(?!공단)"), ("경비원", r"경비원"), ("청원경찰", r"청원경찰"), ("운전원", r"운전원"),
    ("간호사", r"간호사"), ("간호조무사", r"간호조무사"), ("요양보호사", r"요양보호사"), ("사회복지사", r"사회복지사"),
    ("상담사", r"상담사"), ("돌봄전담사", r"돌봄전담사"), ("영양사", r"영양사"), ("주차관리원", r"주차관리원"),
    ("산불감시원", r"산불감시원"), ("안전요원", r"안전요원"),
]


def dday(end, today):
    if not end:
        return None
    return (date.fromisoformat(end) - today).days


def area_text(job):
    if not job["areas"]:
        return "지역은 원문 확인"
    return ", ".join(f"{s} {c}".strip() for s, c in job["areas"])


def job_text(job):
    return f"{job['title']} {' '.join(job['positions'])}"


def is_teacher(job):
    return bool(TEACHER.search(job_text(job)))


def org_text(job):
    """기관 이름의 뒷부분만 (예: '과학기술정보통신부 … 오산우체국' → '오산우체국')"""
    w = job["org"].split()
    if len(w) > 1 and (len(w[-1]) < 5 or w[-1].endswith("사무국")):
        return " ".join(w[-2:])
    return w[-1] if w else "기관은 원문 확인"


def short_title(job):
    """앞의 연도와 뒤의 '채용 공고' 같은 말만 덜어 내요. 다른 말은 바꾸지 않아요."""
    t = re.sub(r"\s*(신규|공개)?\s*(채용|모집|선발|초빙|임용)?\s*(시험)?\s*(시행)?\s*(계획)?\s*(재?공고문?|채용)\s*$", "", job["title"])
    t = re.sub(r"^\s*20\d\d\s*(학년도|년도|년)\s*", "", t).strip()
    return t if len(t) >= 4 else job["title"]


def headcount(job):
    """모든 직급의 인원이 적혀 있을 때만 합계를 내요."""
    m = [re.search(r" (\d+)명$", p) for p in job["positions"]]
    return sum(int(x[1]) for x in m) if m and all(m) else None


def row(job, today):
    d, n = dday(job["end"], today), headcount(job)
    if d is None:
        end = "마감일은 원문 확인"
    else:
        e = date.fromisoformat(job["end"])
        end = f"{e.month}/{e.day}({WEEK[e.weekday()]}) 마감 · " + ("오늘까지" if d == 0 else f"{d}일 남음")
    urgent = ' class="u"' if d is not None and d <= 3 else ""
    return (f'<a class="jr" href="{E(job["url"])}" target="_blank" rel="noopener"><b>{E(short_title(job))}</b>'
            f'<span>{E(org_text(job))} · {E(area_text(job))}</span>'
            f'<span><em{urgent}>{end}</em> · {f"{n}명" if n else "인원은 원문 확인"} · {E(job["etype"])}</span></a>')


def by_region(jobs):
    g = defaultdict(list)
    for j in jobs:
        for s in dict.fromkeys(s for s, _ in j["areas"]) or ["지역 원문 확인"]:
            g[s].append(j)
    return {s: g[s] for s in [s for s in SIDO_ORDER if s in g] + [s for s in g if s not in SIDO_ORDER]}


def regions_html(jobs, today):
    return "".join(
        f'<details class="rgn" style="--c:{SIDO_COLOR.get(s, "#455a64")}"><summary>{E(s)} <i>{len(js)}건</i></summary>'
        + "".join(row(j, today) for j in sorted(js, key=lambda j: j["end"] or "9999")) + "</details>"
        for s, js in by_region(jobs).items())


def title_roles(general, teachers):
    cnt = Counter(name for j in general for name, pat in ROLES if re.search(pat, job_text(j)))
    names = [name for name, _ in ROLES]
    top = sorted(cnt, key=lambda k: (-cnt[k], names.index(k)))[:3]
    if any(re.search(r"기간제\s?교[사원]", job_text(j)) for j in teachers):
        top.append("기간제교사")
    return top


SIDO_COLOR = {  # 지역마다 다른 색 (흰 글씨가 잘 보이는 진한 색)
    "서울": "#c62828", "경기": "#1565c0", "인천": "#00838f", "강원": "#2e7d32", "충북": "#6a1b9a",
    "충남": "#ad1457", "대전": "#4527a0", "세종": "#283593", "전북": "#bf360c", "전남광주": "#33691e",
    "경북": "#5d4037", "대구": "#827717", "경남": "#00695c", "부산": "#0d47a1", "울산": "#37474f",
    "제주": "#e65100", "국외": "#455a64",
}

STYLE = """<style>.nw *{box-sizing:border-box}.nw{font-size:17px;line-height:1.55;color:#222}.nw h2{font-size:21px;margin:28px 0 8px}
.nw .sum{background:#f3f7fd;border-radius:12px;padding:14px 16px}.nw .sum b{font-size:20px}
.nw .jr{display:block;padding:12px 4px;border-bottom:1px solid #e3e7ec;color:#222!important;text-decoration:none!important}
.nw .jr b{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;font-size:18px;line-height:1.4;color:#174a96}
.nw .jr span{display:block;font-size:15.5px;color:#444}.nw .jr em{font-style:normal;font-weight:bold}.nw .jr em.u{color:#c62828}
.nw .rgn{border:1px solid #d9dee5;border-left:6px solid var(--c);border-radius:10px;margin:8px 0;padding:0 14px;background:#fff}
.nw .rgn summary{font-size:19px;font-weight:bold;padding:13px 0;cursor:pointer}.nw .rgn i{font-style:normal;color:#555;font-size:16px;margin-left:4px}
.nw .btn{display:block;width:100%;text-align:center;background:#1f5fbf;color:#fff!important;text-decoration:none!important;font-weight:bold;font-size:17px;border:2px solid #1f5fbf;border-radius:10px;padding:12px;margin:10px 0;cursor:pointer}
.nw .btn.s{background:#fff;color:#1f5fbf!important}.nw .ft{font-size:14px;color:#555;background:#f7f7f7;border-radius:10px;padding:12px 14px;margin-top:24px}</style>"""

# 휴대폰은 공유 창(카톡 등)을 열고, 안 되는 곳은 주소를 복사해요
SHARE = """<button class="btn s" type="button" onclick="var b=this,u=location.href.split('#')[0].split('?')[0];if(navigator.share){navigator.share({title:document.title,url:u}).catch(function(){})}else if(navigator.clipboard){navigator.clipboard.writeText(u).then(function(){b.textContent='주소를 복사했어요. 카톡에 붙여 넣어 주세요'})}">일자리 찾는 분께 이 글 보내기</button>"""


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

    teachers = [j for j in new if is_teacher(j)]
    general = [j for j in new if not is_teacher(j)]
    order = [s for s in by_region(new) if s != "지역 원문 확인"]
    urgent = [j for j in jobs if (dday(j["end"], today) is not None and dday(j["end"], today) <= 2)]

    # 앞부분(날짜~건수)은 중복 게시 확인에 쓰이니 그대로 둬요
    title = f"{today.month}월 {today.day}일({WEEK[today.weekday()]}) 전국 공공기관 채용공고 {len(new)}건"
    roles = title_roles(general, teachers)
    if roles:
        title += f": {', '.join(roles)}"
    # 블로거 '검색 설명'은 150바이트(한글 약 50자)까지만 저장돼요
    desc = f"{today.month}월 {today.day}일 새로 올라온 전국 시군구청, 교육청, 공공기관 채용공고 {len(new)}건 지역별 정리."
    labels = ["공공일자리", "오늘의 채용공고"] + order  # 지역 라벨: 블로그 안 지역별 모아보기

    soon = sorted((j for j in general if j["end"]), key=lambda j: j["end"])[:5]
    many = sorted((j for j in general if (headcount(j) or 0) >= 2), key=lambda j: -headcount(j))[:5]
    parts = [STYLE + f"""<div class="nw">
<div class="sum"><b>{today.month}월 {today.day}일 새 공고 {len(new)}건</b><br>일반 일자리 {len(general)}건 · 교사·강사 {len(teachers)}건<br>공고를 누르면 나라일터 원문이 열려요. 자격, 급여, 근무시간은 원문에서 확인하세요.</div>"""]

    def section(name, body):
        parts.append(f"<h2>{name}</h2>{body}")

    # 공고가 적은 날은 같은 공고가 되풀이되지 않게 지역별 목록만 보여요
    if len(general) > 10:
        section("먼저 마감되는 일자리", "".join(row(j, today) for j in soon))
        if many:
            section("많이 뽑는 일자리", "".join(row(j, today) for j in many))
    if general:
        section(f"우리 지역 일자리 ({len(general)}건)", "<div>지역을 누르면 공고가 펼쳐져요.</div>" + regions_html(general, today))
    if teachers:
        section(f"교사·강사 ({len(teachers)}건)", regions_html(teachers, today))
    parts.append(f"""<div style="margin-top:24px"><a class="btn" href="{SEARCH_URL}" target="_blank" rel="noopener">지금 지원할 수 있는 전체 {data['count']}건에서 찾기</a>
<a class="btn s" href="{SEARCH_URL}?due=3" target="_blank" rel="noopener">3일 안에 마감되는 공고 보기</a>
{SHARE}</div>
<div class="ft">출처: {E(data['source'])} · 공공데이터 이용허락범위 제한 없음<br>
{E(data['updated'])} 기준 자동 정리본이라 그 뒤 기관이 바꾼 내용은 빠져 있을 수 있어요. 근무지가 여러 곳인 공고는 지역마다 실었어요.<br>
{BLOG_NAME}는 개인이 운영하는 정보 모음이며 인사혁신처·각 채용기관과 관련이 없어요. 정확한 내용과 접수는 반드시 원문 공고를 따라 주세요.</div></div>""")

    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    (out / f"post_{t8}.html").write_text("\n".join(parts), encoding="utf-8")
    (out / f"post_{t8}.ids.json").write_text(json.dumps([j["id"] for j in new]), encoding="utf-8")
    (out / f"post_{t8}.json").write_text(json.dumps({"title": title, "description": desc, "permalink": f"public-jobs-{today.isoformat()}", "labels": labels, "new": len(new), "urgent": len(urgent)}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"제목: {title}\n라벨: {labels}\n새 공고 {len(new)}건, 마감 임박 {len(urgent)}건 → out/post_{t8}.html")


if __name__ == "__main__":
    main()
