"""행정안전부 '생활쓰레기배출정보' 전국 데이터 → waste.json (서버 없이도 전국 배출 요일을 보여주려고)

준비: .env 에 DATA_GO_KR_KEY=인증키 (server.py 가 쓰던 그 키)
실행: VS Code 에서 이 파일을 열고 ▷(Run Python File)  → 전국
      (옵션: --filter 전북  → 시도 이름에 그 글자가 들어간 곳만)
결과: waste.json (이 파일과 같은 폴더, tools 안에 있으면 상위 폴더) → GitHub 맨 바깥(index.html 옆)에 올려요.
시군구마다 대표 행 몇 개만 남겨서 파일을 작게 만들어요.
"""
import argparse, json, os, re, sys, time
import urllib.error, urllib.parse, urllib.request

URL = "https://apis.data.go.kr/1741000/household_waste_info/info"
HERE = os.path.dirname(os.path.abspath(__file__))
_root = os.path.join(HERE, "..") if os.path.basename(HERE) == "tools" else HERE

ap = argparse.ArgumentParser()
ap.add_argument("--filter", default="", help="시도 이름에 들어간 글자 (예: 전북)")
ap.add_argument("--rows", type=int, default=100)
ap.add_argument("--keep", type=int, default=12, help="시군구마다 남길 행 수")
ap.add_argument("--max-pages", type=int, default=3000)
ap.add_argument("--out", default=os.path.join(_root, "waste.json"))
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


def get(url, tries=5):
    for n in range(1, tries + 1):
        try:
            with urllib.request.urlopen(url, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"HTTP {e.code}: " + e.read().decode("utf-8", "replace")[:200])
        except OSError as e:
            if n == tries:
                raise
            print(f"\n  (응답이 느려요: {type(e).__name__}) {n}/{tries-1}번째 다시 시도…")
            time.sleep(2 * n)


KEEP_KEY = re.compile(r"^(CTPV_NM|SGG_NM)$|_EMSN_(DOW|BGNG_TM|END_TM|MTHD)$|NCLCT|NOT_CLCT|DEPT_NM|TELNO|TEL_NO|EMSN_PLC", re.I)


def slim(it):
    return {k: v for k, v in it.items() if KEEP_KEY.search(k) and v not in (None, "")}


def page(enc, n):
    q = f"serviceKey={enc}&pageNo={n}&numOfRows={a.rows}&type=json"
    j = json.loads(get(URL + "?" + q))
    b = (j.get("response") or {}).get("body") or {}
    it = (b.get("items") or {}).get("item") if isinstance(b.get("items"), dict) else b.get("items")
    if it is None:
        it = []
    if isinstance(it, dict):
        it = [it]
    return it, int(b.get("totalCount") or 0), j


def main():
    key = load_key()
    if not key:
        sys.exit("인증키가 없어요. .env 에 DATA_GO_KR_KEY=... 를 넣어 주세요.")
    enc = key if "%" in key else urllib.parse.quote(key, safe="")
    items, total, j = page(enc, 1)
    if not items:
        sys.exit("목록이 비었어요. 응답 앞부분: " + json.dumps(j, ensure_ascii=False)[:400])
    pages = min((total + a.rows - 1) // a.rows, a.max_pages)
    print(f"전체 {total}건 → {pages}쪽을 받아요 (하루 호출 한도 확인: 쪽 수만큼 사용)")
    groups = {}

    def add(rows):
        for it in rows:
            if a.filter and a.filter not in str(it.get("CTPV_NM", "")):
                continue
            k = f'{it.get("CTPV_NM","")}|{it.get("SGG_NM","")}'
            g = groups.setdefault(k, [])
            if len(g) < a.keep:
                g.append(slim(it))

    add(items)
    for n in range(2, pages + 1):
        try:
            rows, _, _ = page(enc, n)
        except Exception as e:
            print(f"\n{n}쪽에서 계속 실패해서 여기까지만 저장해요: {e}")
            break
        add(rows)
        print(f"  … {n}/{pages}쪽 (시군구 {len(groups)}곳)", end="\r")
        time.sleep(0.1)
    json.dump(groups, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"\n시군구 {len(groups)}곳 저장 → {os.path.abspath(a.out)} ({os.path.getsize(a.out)//1024}KB)")


main()
