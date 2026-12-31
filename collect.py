"""나라일터 공공채용 공고를 받아서, 지원할 수 있는 공고만 골라 정리해요.

    python collect.py             최근 45일 등록분에서 마감 전 공고를 골라 site/data/jobs.json 저장

정확성 원칙
- 화면에 보여주는 사실(기관명, 제목, 채용직급·인원, 근무지역, 등록일, 마감일)은 API 값을 그대로 써요.
  급여·근무시간처럼 API에 없는 값은 만들어 내지 않고 '원문 확인'으로 안내해요.
- 마감일이 지난 공고, 합격자·면접·결과 발표 같은 '채용 결과 공지'는 빼요.
- 고용형태·직무 분류는 제목과 채용직급에 들어 있는 단어로만 붙여요 (추측하지 않아요).
- 매일 처음부터 다시 받아서, 기관이 고치거나 내린 공고는 다음 날 그대로 반영돼요.
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_test import call, load_key  # noqa: E402
from regions import parse_area  # noqa: E402

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SITE_DATA = ROOT / "site" / "data"
CACHE = DATA / "detail_cache.json"
KST = timezone(timedelta(hours=9))
LOOKBACK_DAYS = 45

INST = {"g01": "국가기관", "g02": "지자체", "g03": "공공기관", "g04": "교육청"}

# 채용 결과·일정 공지 (새로 지원하는 공고가 아님)
NOT_OPENING = re.compile(
    r"합격자|합격 ?공고|합격 ?발표|면접\s*(시험)?\s*(일정|계획|안내|장소|실시)|서류\s*전형\s*(결과|합격)|"
    r"결과\s*(공고|발표|안내)|최종\s*결과|채용\s*취소|공고\s*취소|취소\s*공|임용\s*포기|응시자\s*명단|"
    r"시험\s*(장소|일정)\s*(공고|안내)|명단\s*공고|추가\s*합격"
)

ETYPE_RULES = [  # (분류, 단어) 위에서부터 먼저 맞는 것
    ("자원봉사", r"자원봉사"),
    ("공무직", r"공무직|무기계약|무기직"),
    ("기간제", r"기간제|대체\s*인력|대체\s*근로|대체직|휴직\s*대체|한시\s*인력|단기|계절\s*근로|일용"),
    ("청원경찰", r"청원경찰"),
    ("임원·간부", r"비상임|상임이사|상임감사|임원|개방형|공모직위|과장급|원장|단장|사무국장|소장"),
    ("임기제·계약직", r"임기제|계약직|상시계약|촉탁|위촉"),
    ("인턴", r"인턴"),
    ("강사·교원", r"강사|교원|교사|코치|지도자"),
    ("정규직", r"정규직|일반직|전문직|연구직|직원\s*(공개|신규)?\s*채용"),
    ("공무원", r"\d급|공무원|군무원|부사관|경력경쟁|공개경쟁|전입|소방"),
]

JOB_TAGS = [
    ("교사·강사", r"교원|교사|강사"),
    ("운전", r"운전|기사|버스|운행"),
    ("조리·급식", r"조리|급식|영양"),
    ("환경·미화", r"미화|환경\s*정비|청소|환경관리|환경미화"),
    ("시설·경비", r"시설|경비|방호|보안|당직|기계|전기|보일러|영선|관리원|지킴이|안전요원|건물관리"),
    ("사무·행정", r"사무|행정|실무사|서무|민원|전산|자료"),
    ("돌봄·복지", r"돌봄|복지|요양|보육|상담|생활지도|활동지원|방문건강"),
    ("집배·물류", r"집배|배달|우정실무|물류|택배|소포"),
    ("농림·축산", r"농업|농촌|산림|숲|축산|가축|방역|산불|조경|병해충"),
    ("보건·의료", r"간호|보건|의료|임상|약사|치위생|물리치료"),
    ("주차·단속", r"주차|단속|지도원|감시원"),
]


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def clean(s):
    s = (s or "").replace("&apos;", "'").replace("&quot;", '"').replace("&amp;", "&")
    s = s.replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"\s+", " ", s).strip()


def fmt_date(yyyymmdd):
    s = (yyyymmdd or "").strip()
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if re.fullmatch(r"\d{8}", s) else ""


def fetch_list(key, today):
    begin = (today - timedelta(days=LOOKBACK_DAYS)).isoformat()
    rows, page = [], 1
    while True:
        items, total = call("getList", key, pageNo=page, numOfRows=100, Pblanc_ty="", Instt_se="",
                            Begin_de=begin, End_de=today.isoformat(), Sort_order="내림차순")
        rows += items
        if not items or len(rows) >= total or page >= 80:
            break
        page += 1
    if len(rows) < total:
        print(f"  주의: 전체 {total}건 중 {len(rows)}건만 받았어요")
    return rows


def fetch_detail(key, idx):
    detail, _ = call("getItem", key, idx=idx)
    pos, _ = call("getItemPosition", key, idx=idx)
    d = detail[0] if detail else {}
    return {
        "contents": clean(d.get("contents")),
        "links": [clean(d.get(k)) for k in ("link01", "link02", "link03") if clean(d.get(k))],
        "positions": [{"name": clean(p.get("name")), "cnt": clean(p.get("cnt"))} for p in pos if clean(p.get("name"))],
    }


def classify(text, rules):
    return [name for name, pat in rules if re.search(pat, text)]


def main():
    key = load_key()
    now = datetime.now(KST)
    today = now.date()
    t8 = today.strftime("%Y%m%d")
    DATA.mkdir(exist_ok=True)
    SITE_DATA.mkdir(parents=True, exist_ok=True)

    rows = fetch_list(key, today)
    print(f"받은 공고 {len(rows)}건")

    stats = {"closed": 0, "not_opening": 0, "dup": 0}
    seen, candidates = set(), []
    for r in rows:
        idx = r.get("idx")
        if not idx or idx in seen:
            stats["dup"] += 1
            continue
        seen.add(idx)
        end = (r.get("enddate") or "").strip()
        if re.fullmatch(r"\d{8}", end) and end < t8:
            stats["closed"] += 1
            continue
        if NOT_OPENING.search(clean(r.get("title"))):
            stats["not_opening"] += 1
            continue
        candidates.append(r)

    cache = load_json(CACHE, {})
    todo = [r for r in candidates if cache.get(r["idx"], {}).get("moddate") != r.get("moddate", "")]
    print(f"상세 받을 공고 {len(todo)}건 (나머지는 저장해 둔 것 사용)")

    def one(r):
        try:
            return r["idx"], {"moddate": r.get("moddate", ""), **fetch_detail(key, r["idx"])}
        except SystemExit as e:  # 한 건 실패로 전체를 멈추지 않아요 (다음 실행 때 다시 받음)
            return r["idx"], str(e)

    fetched = failed = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for n, (idx, c) in enumerate(pool.map(one, todo), 1):
            if isinstance(c, str):
                failed += 1
            else:
                cache[idx] = c
                fetched += 1
            if n % 100 == 0:
                CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
                print(f"  {n}/{len(todo)}", flush=True)
    if failed:
        print(f"  상세 실패 {failed}건 — 이번 결과에서는 빠지고 다음 실행 때 다시 받아요")
    live = {r["idx"] for r in candidates}
    cache = {k: v for k, v in cache.items() if k in live}
    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print(f"상세 새로 받음 {fetched}건")

    jobs = []
    for r in candidates:
        c = cache.get(r["idx"])
        if not c:
            continue
        title = clean(r.get("title"))
        if NOT_OPENING.search(c["contents"][:120]):  # 제목은 '채용 공고'인데 본문이 합격자 공지인 경우
            stats["not_opening"] += 1
            continue
        pos_text = " ".join(p["name"] for p in c["positions"])
        text = f"{title} {pos_text}"
        etype = (classify(text, ETYPE_RULES) or ["기타"])[0]
        jobs.append({
            "id": r["idx"],
            "title": title,
            "org": clean(r.get("insttname")),
            "inst": INST.get(r.get("type02"), "기타"),
            "etype": etype,
            "tags": classify(text, JOB_TAGS),
            "areas": parse_area(r.get("areacode")),
            # 인원 0 은 '정해지지 않음'으로 와요 → 인원은 빼고 직급만
            "positions": [f"{p['name']} {p['cnt']}명" if p["cnt"].isdigit() and p["cnt"] != "0" else p["name"] for p in c["positions"]],
            "reg": fmt_date(r.get("regdate")),
            "end": fmt_date(r.get("enddate")),
            "url": f"https://www.gojobs.go.kr/apmView.do?empmnsn={r['idx']}&searchJobsecode=020",
            "summary": c["contents"][:400],
        })
    jobs.sort(key=lambda j: (j["end"] or "9999", j["reg"]))

    out = {
        "updated": now.strftime("%Y-%m-%d %H:%M"),
        "source": "인사혁신처 나라일터 (공공데이터포털 '인사혁신처_공공취업정보 조회 서비스')",
        "count": len(jobs),
        "jobs": jobs,
    }
    for path in (SITE_DATA / "jobs.json", DATA / f"jobs_{t8}.json"):
        path.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"마감 지난 공고 {stats['closed']}건, 결과·일정 공지 {stats['not_opening']}건 제외")
    print(f"지원 가능한 공고 {len(jobs)}건 저장 → site/data/jobs.json")


if __name__ == "__main__":
    main()
