"""행정안전부 '생활쓰레기배출정보' 전국 데이터 → waste.json (서버 없이도 전국 배출 요일을 보여주려고)

준비: .env 에 DATA_GO_KR_KEY=인증키 (server.py 가 쓰던 그 키)
실행: VS Code 에서 이 파일을 열고 ▷(Run Python File)
      → 수거함 파일(points*.json)에 나온 모든 시군구를 하나씩 받아요 (전국을 한 번에 받으면 서버가 504로 끊겨요)
      (옵션: --sgg 군산시,서천군  → 이 시군구만)
결과: waste.json (이 파일과 같은 폴더, tools 안에 있으면 상위 폴더) → GitHub 맨 바깥(index.html 옆)에 올려요.
시군구마다 대표 행 몇 개만 남겨서 파일을 작게 만들어요.
"""
import argparse, json, os, re, sys, time
import urllib.error, urllib.parse, urllib.request

URL = "https://apis.data.go.kr/1741000/household_waste_info/info"
HERE = os.path.dirname(os.path.abspath(__file__))
_root = os.path.join(HERE, "..") if os.path.basename(HERE) == "tools" else HERE

ap = argparse.ArgumentParser()
ap.add_argument("--sgg", default="", help="받을 시군구 이름을 쉼표로 (예: 군산시,서천군). 생략하면 수거함 파일(points*.json)에 나온 모든 시군구")
ap.add_argument("--rows", type=int, default=100)
ap.add_argument("--keep", type=int, default=12, help="시군구마다 남길 행 수")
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


def get(url, tries=4):
    """느리거나(시간 초과·504) 끊기면 쉬었다가 다시 시도해요."""
    last = None
    for n in range(1, tries + 1):
        try:
            with urllib.request.urlopen(url, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code < 500:
                raise RuntimeError(f"HTTP {e.code}: " + e.read().decode("utf-8", "replace")[:200])
        except OSError as e:
            last = type(e).__name__
        if n < tries:
            time.sleep(2 * n)
    raise RuntimeError(f"{last} (여러 번 시도했지만 실패)")


KEEP_KEY = re.compile(r"^(CTPV_NM|SGG_NM)$|_EMSN_(DOW|BGNG_TM|END_TM|MTHD)$|NCLCT|NOT_CLCT|DEPT_NM|TELNO|TEL_NO|EMSN_PLC", re.I)


def slim(it):
    return {k: v for k, v in it.items() if KEEP_KEY.search(k) and v not in (None, "")}


def fetch_sgg(enc, name):
    q = f"serviceKey={enc}&pageNo=1&numOfRows={a.rows}&" + urllib.parse.urlencode({"cond[SGG_NM::LIKE]": name})
    j = json.loads(get(URL + "?" + q))
    b = (j.get("response") or {}).get("body") or {}
    it = b.get("items")
    it = it.get("item") if isinstance(it, dict) else it
    if it is None:
        return []
    return [it] if isinstance(it, dict) else it


def sgg_names():
    """수거함 파일에 나온 주소에서 시·군·구 이름을 모아요."""
    names = set()
    for f in ("points.json", "points_battery.json", "points_appliance.json"):
        for d in (_root, HERE):
            fp = os.path.join(d, f)
            if os.path.exists(fp):
                for pt in json.load(open(fp, encoding="utf-8")):
                    toks = (pt.get("addr") or "").split()
                    for t in toks[1:3]:
                        if re.search(r"[시군구]$", t):
                            names.add(t)
                break
    names |= {"군산시", "서천군"}  # 수거함 주소에 없어도 꼭 받을 곳
    return sorted(names)


def main():
    key = load_key()
    if not key:
        sys.exit("인증키가 없어요. .env 에 DATA_GO_KR_KEY=... 를 넣어 주세요.")
    enc = key if "%" in key else urllib.parse.quote(key, safe="")
    names = [x.strip() for x in a.sgg.split(",") if x.strip()] or sgg_names()
    if not names:
        sys.exit("받을 시군구가 없어요. --sgg 군산시,서천군 처럼 직접 지정해 주세요.")
    print(f"시군구 {len(names)}곳을 하나씩 받아요 (호출 {len(names)}번)")
    groups, fail = {}, []
    for i, name in enumerate(names, 1):
        try:
            rows = fetch_sgg(enc, name)
        except Exception as e:
            fail.append(name)
            print(f"\n  {name}: 실패 ({e})")
            continue
        for it in rows:
            k = f'{it.get("CTPV_NM","")}|{it.get("SGG_NM","")}'
            g = groups.setdefault(k, [])
            if len(g) < a.keep:
                g.append(slim(it))
        print(f"  … {i}/{len(names)} {name} (누적 {len(groups)}곳)        ", end="\r")
        time.sleep(0.1)
    json.dump(groups, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"\n시군구 {len(groups)}곳 저장 → {os.path.abspath(a.out)} ({os.path.getsize(a.out)//1024}KB)")
    if fail:
        print("받지 못한 곳:", ", ".join(fail), "→ 다시 실행하거나 --sgg 로 따로 받아 보세요.")


main()
