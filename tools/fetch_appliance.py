"""한국환경공단 '중소형 폐가전 수거함 거점 정보 조회 서비스' → points_appliance.json

준비: ① data.go.kr 에서 이 API '활용신청' 승인  ② 이 폴더(또는 상위 폴더)의 .env 에 DATA_GO_KR_KEY=인증키
실행: VS Code 에서 이 파일을 열고 오른쪽 위 ▷(Run Python File) 클릭  → 전국 거점을 받아요
      (터미널: python fetch_appliance.py --filter 군산  처럼 옵션을 줄 수도 있어요)
      (기본 호출 이름: getlist)
위도·경도가 있는 거점만 저장하고, 주소만 있는 거점은 개수만 알려 줘요.
"""
import argparse, json, os, re, sys, time
import urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

BASE = "https://apis.data.go.kr/B552584/wstElcCltInfo"
HERE = os.path.dirname(os.path.abspath(__file__))

ap = argparse.ArgumentParser()
ap.add_argument("--filter", default="", help="이 글자가 주소 등에 들어간 거점만 (예: 군산). 생략하면 전국")
ap.add_argument("--op", default="", help="호출 이름 (API 상세 화면의 '요청주소' 마지막 부분)")
ap.add_argument("--rows", type=int, default=100)  # 이 API는 한 번에 100건까지
ap.add_argument("--param", action="append", default=[], help="추가 요청변수  예: --param returnType=json --param stdgCd=4513000000")
# tools 폴더 안에 있으면 상위 폴더에, 프로젝트 폴더 바로 안에 있으면 그 폴더에 저장
_root = os.path.join(HERE, "..") if os.path.basename(HERE) == "tools" else HERE
ap.add_argument("--out", default=os.path.join(_root, "points_appliance.json"))
a = ap.parse_args()


def load_key():
    k = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if k:
        return k
    for d in (HERE, os.path.join(HERE, "..")):
        p = os.path.join(d, ".env")
        if os.path.exists(p):
            for line in open(p, encoding="utf-8"):
                if line.strip().startswith("DATA_GO_KR_KEY="):
                    return line.split("=", 1)[1].strip().strip("\"'")
    return ""


def rows_of(text):
    """JSON 또는 XML 응답에서 거점 목록(dict 리스트)과 전체 개수를 찾아요."""
    t = text.lstrip("﻿").strip()
    if t[:1] in "{[":
        obj = json.loads(t)
        total = None

        def find(o):
            nonlocal total
            if isinstance(o, dict):
                for k, v in o.items():
                    if k.lower() == "totalcount":
                        try:
                            total = int(v)
                        except (TypeError, ValueError):
                            pass
                for v in o.values():
                    r = find(v)
                    if r is not None:
                        return r
            elif isinstance(o, list) and o and isinstance(o[0], dict):
                return o
            return None

        return find(obj) or [], total
    root = ET.fromstring(t)
    total = None
    tc = root.find(".//totalCount")
    if tc is not None and (tc.text or "").strip().isdigit():
        total = int(tc.text)
    items = [{c.tag: (c.text or "").strip() for c in it} for it in root.iter("item")]
    return items, total


def get(url, tries=5):
    """느리거나 끊기면 잠깐 쉬었다가 다시 시도해요 (최대 tries번)."""
    for n in range(1, tries + 1):
        try:
            return _get(url)
        except (TimeoutError, OSError) as e:  # 시간 초과·연결 끊김 (HTTP 오류 제외)
            if isinstance(e, urllib.error.HTTPError) or n == tries:
                raise
            print(f"\n  (응답이 느려요: {type(e).__name__}) {n}/{tries-1}번째 다시 시도…")
            time.sleep(2 * n)


def _get(url):
    try:
        with urllib.request.urlopen(url, timeout=40) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        msg = re.findall(r'(?:errMsg|returnAuthMsg|resultMsg|message)["<>:\s]*([^"<,\n]+)', body)
        raise RuntimeError(f"HTTP {e.code} / " + (" · ".join(dict.fromkeys(m.strip() for m in msg)) or body[:150]))


def pick(d, pats):
    """열 이름 패턴을 앞에서부터 차례로 시도해서 처음 찾은 값을 돌려줘요."""
    for pat in [pats] if isinstance(pats, str) else pats:
        for k, v in d.items():
            if re.search(pat, k, re.I) and str(v).strip():
                return str(v).strip()
    return ""


def main():
    key = load_key()
    if not key:
        sys.exit("인증키가 없어요. .env 에 DATA_GO_KR_KEY=... 를 넣어 주세요.")
    enc = key if "%" in key else urllib.parse.quote(key, safe="")
    extra = "".join("&" + urllib.parse.quote(x, safe="=&") for x in a.param)
    ops = [a.op] if a.op else ["getlist"]
    variants = ["&returnType=json", ""]
    all_rows, ok_url = [], None
    fmt = ""
    for op in ops:
        url0 = BASE + ("/" + op if op else "")
        for v in variants:
            q = f"serviceKey={enc}&pageNo=1&numOfRows={a.rows}" + v + extra
            try:
                txt = get(url0 + "?" + q)
                rs, total = rows_of(txt)
            except Exception as e:
                print(f"- /{op} ({v.replace('&', ' ').strip() or '기본형식'}) 실패: {e}")
                continue
            if rs:
                ok_url, all_rows, fmt = url0, rs, v
                print(f"- {url0} 성공 (전체 {total}건)")
                break
            print(f"- {url0} 응답은 왔지만 거점 목록이 없어요. 응답 앞부분: {txt[:300]!r}")
        if ok_url:
            break
    if not ok_url:
        sys.exit("호출에 실패했어요. API 상세 화면의 '요청주소'와 '요청변수'를 확인해서 --op 로 지정해 보세요.")
    page = 1
    while total and len(all_rows) < total and page < 500:
        page += 1
        q = f"serviceKey={enc}&pageNo={page}&numOfRows={a.rows}" + fmt + extra
        try:
            rs, _ = rows_of(get(ok_url + "?" + q))
        except Exception as e:
            print(f"\n{page}쪽에서 계속 실패해서 여기까지 받은 {len(all_rows)}건만 저장해요: {e}")
            break
        if not rs:
            break
        all_rows += rs
        print(f"  … {len(all_rows)}/{total}건 받는 중", end="\r")
        time.sleep(0.15)

    pts, seen, nocoord = [], set(), 0
    for d in all_rows:
        if a.filter and a.filter not in " ".join(str(v) for v in d.values()):
            continue
        try:
            la = pick(d, [r"^bldgLat$", r"위도", r"lat"])
            lo = pick(d, [r"^bldgLot$", r"경도", r"lng|lon|lot$"])
            if not (la and lo):  # '위경도' 처럼 한 칸에 "위도, 경도" 로 올 때
                m = re.findall(r"\d+\.\d+", pick(d, r"위경도|latlng|coord"))
                la, lo = (m + ["", ""])[:2]
                if m and float(la) > 100:
                    la, lo = lo, la
            lat, lng = float(la), float(lo)
        except ValueError:
            nocoord += 1
            continue
        if not (33 <= lat <= 39 and 124 <= lng <= 132):
            nocoord += 1
            continue
        key2 = (round(lat, 5), round(lng, 5))
        if key2 in seen:
            continue
        seen.add(key2)
        name = pick(d, [r"^instlPstnNm$", r"설치위치명|거점명|위치명", r"명칭|name"]) or "소형가전 수거함"
        addr = pick(d, [r"^roadNmAddr$", r"^lotnoAddr$", r"도로명|주소|addr", r"^rgnNm$|지역명"])
        pts.append({"type": "appliance", "name": name[:40], "addr": addr[:60], "lat": round(lat, 6), "lng": round(lng, 6)})
    json.dump(pts, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"받은 {len(all_rows)}건 중 {len(pts)}곳 저장 (좌표 없음/이상 {nocoord}곳) → {os.path.abspath(a.out)}")
    if all_rows:
        print("응답 열 이름:", ", ".join(all_rows[0].keys()))


main()
