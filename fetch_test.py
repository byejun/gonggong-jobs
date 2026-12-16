"""나라일터(인사혁신처 공공취업정보) API가 무엇을 주는지 확인하는 테스트.

    python fetch_test.py            최근 7일 등록 공고를 받아서 요약을 보여줘요
    python fetch_test.py 14         최근 14일

인증키는 .env 의 DATA_GO_KR_KEY 에서 읽어요. 화면에 키를 출력하지 않아요.
받은 원본은 data/narailteo_<날짜>.json 에 저장돼요.
"""
import http.client
import json
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = "https://apis.data.go.kr/1760000/PblJobService"
INSTT = {"g01": "국가공무원", "g02": "지방공무원", "g03": "공공기관", "g04": "교육청"}
PBLANC = {"e01": "공개경쟁", "e02": "경력경쟁", "e03": "계약직", "e04": "행정지원인력", "e06": "공모직위", "e07": "전입공모", "e08": "공공기관 채용"}


def load_key():
    import os
    if os.environ.get("DATA_GO_KR_KEY"):  # GitHub Actions 에서는 Secret 으로 들어와요
        return os.environ["DATA_GO_KR_KEY"].strip()
    env = ROOT / ".env"
    for line in env.read_text(encoding="utf-8").splitlines():
        if line.startswith("DATA_GO_KR_KEY="):
            key = line.split("=", 1)[1].strip().strip('"')
            if key:
                return key
    sys.exit(".env 의 DATA_GO_KR_KEY 가 비어 있어요. 인증키(Decoding)를 붙여넣고 저장해 주세요.")


def call(path, key, **params):
    q = urllib.parse.urlencode({"serviceKey": key, **params})
    req = urllib.request.Request(f"{BASE}/{path}?{q}", headers={"User-Agent": "jobs-blog-test/0.1"})
    for attempt in range(4):  # 잠깐 끊기는 인터넷·서버 오류는 몇 번 다시 시도
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read().decode("utf-8", errors="replace")
            break
        except (OSError, http.client.HTTPException) as e:
            if attempt == 3:
                raise SystemExit(f"연결 실패: {e}")
            time.sleep(3 * (attempt + 1))
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        sys.exit(f"응답이 XML이 아니에요 (앞부분): {raw[:300]}")
    code = root.findtext(".//resultCode")
    if code not in (None, "00", "0", "000"):
        sys.exit(f"API 오류 {code}: {root.findtext('.//resultMsg')}  (승인 직후라면 1~2시간 뒤 다시 해보세요)")
    items = [{c.tag: (c.text or "").strip() for c in it} for it in root.iter("item")]
    return items, int(root.findtext(".//totalCount") or 0)


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    key = load_key()
    begin = (date.today() - timedelta(days=days)).isoformat()
    end = date.today().isoformat()
    every, page = [], 1
    while True:
        items, total = call("getList", key, pageNo=page, numOfRows=100, Pblanc_ty="", Instt_se="",
                            Begin_de=begin, End_de=end, Sort_order="내림차순")
        every += items
        print(f"  {page}쪽 받음 ({len(every)}/{total})")
        if not items or len(every) >= total or page >= 30:
            break
        page += 1

    (ROOT / "data").mkdir(exist_ok=True)
    out = ROOT / "data" / f"narailteo_{date.today():%Y%m%d}.json"
    out.write_text(json.dumps(every, ensure_ascii=False, indent=1), encoding="utf-8")

    today = date.today().strftime("%Y%m%d")
    open_now = [i for i in every if (i.get("enddate") or "99999999") >= today]
    print(f"\n최근 {days}일 등록 공고 {len(every)}건, 그중 마감 안 된 공고 {len(open_now)}건")
    print("기관구분:", dict(Counter(INSTT.get(i.get("type01"), i.get("type01")) for i in every)))
    print("공고유형:", dict(Counter(PBLANC.get(i.get("type02"), i.get("type02")) for i in every)))
    print("지역코드 상위:", Counter(i.get("areacode") for i in every).most_common(12))
    print("\n예시 10건")
    for i in every[:10]:
        print(f"  [{INSTT.get(i.get('type01'), '?')}/{PBLANC.get(i.get('type02'), '?')}] {i.get('insttname')} | {i.get('title')} | 마감 {i.get('enddate')}")
    if every:
        detail, _ = call("getItem", key, idx=every[0]["idx"])
        print("\n상세조회 필드:", list(detail[0].keys()) if detail else "(없음)")
    print(f"\n원본 저장: {out}")


if __name__ == "__main__":
    main()
