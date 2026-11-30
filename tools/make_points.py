"""공공데이터 CSV → points.json (바른분리 앱이 시작할 때 자동으로 읽어요)

사용법 (이 폴더에서):
  python tools/make_points.py 전국의류수거함표준데이터.csv --type clothes --filter 군산
  python tools/make_points.py 폐건전지.csv --type battery --where "수거품목명=건전지|전지|배터리" --out points_battery.json

  --type    clothes(의류) | appliance(소형가전) | battery(종이팩·폐건전지)
  --filter  이 글자가 들어간 행만 (예: 군산). 생략하면 전국 전체
  --out     저장할 파일 (기본 points.json). 종류별로 따로: points_battery.json, points_appliance.json
  --add     기존 파일에 이어 붙이기 (생략하면 새로 만들기)
위도·경도 열이 있는 CSV만 지원해요. UTF-8, EUC-KR(CP949) 모두 읽어요.
"""
import argparse, csv, io, json, os, re, sys

ap = argparse.ArgumentParser()
ap.add_argument("csv")
ap.add_argument("--type", default="clothes", choices=["clothes", "appliance", "battery"])
ap.add_argument("--filter", default="")
ap.add_argument("--add", action="store_true")
ap.add_argument("--where", default="", help='열이름=정규식  예: "수거품목명=건전지|전지|배터리" (그 열이 맞는 행만)')
ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "points.json"))
a = ap.parse_args()

raw = open(a.csv, "rb").read()
for enc in ("utf-8-sig", "cp949"):
    try:
        text = raw.decode(enc)
        break
    except UnicodeDecodeError:
        continue
else:
    sys.exit("파일 인코딩을 읽지 못했어요 (UTF-8 / EUC-KR 이 아니에요)")

rows = list(csv.reader(io.StringIO(text)))
head = [h.strip() for h in rows[0]]
def idx(pat):
    return next((i for i, h in enumerate(head) if re.search(pat, h, re.I)), -1)
iLat, iLng = idx(r"위도|latitude|^lat"), idx(r"경도|longitude|^lng|^lon")
iName = idx(r"설치장소명|장소명|시설명|상세위치|설치위치|설치장소|수거함명")
iAddr = idx(r"도로명|소재지|주소|addr")
if iLat < 0 or iLng < 0:
    sys.exit("위도·경도 열을 찾지 못했어요. 열 이름: " + ", ".join(head))

wcol, wre = -1, None
if a.where:
    wn, _, wp = a.where.partition("=")
    wcol = next((i for i, h in enumerate(head) if h == wn.strip()), -1)
    if wcol < 0:
        sys.exit("--where 열을 찾지 못했어요: " + wn)
    wre = re.compile(wp)
pts, seen, skip = [], set(), 0
for r in rows[1:]:
    if not r or len(r) <= max(iLat, iLng):
        continue
    if a.filter and a.filter not in " ".join(r):
        continue
    if wre and not (wcol < len(r) and wre.search(r[wcol])):
        continue
    try:
        lat, lng = float(r[iLat]), float(r[iLng])
    except ValueError:
        skip += 1
        continue
    if not (33 <= lat <= 39 and 124 <= lng <= 132):
        skip += 1
        continue
    key = (a.type, round(lat, 5), round(lng, 5))
    if key in seen:
        continue
    seen.add(key)
    addr = r[iAddr].strip() if iAddr >= 0 and iAddr < len(r) else ""
    name = (r[iName].strip() if iName >= 0 and iName < len(r) else "") or addr or "수거함"
    pts.append({"type": a.type, "name": name[:40], "addr": addr[:60], "lat": round(lat, 6), "lng": round(lng, 6)})

old = []
if a.add and os.path.exists(a.out):
    old = [p for p in json.load(open(a.out, encoding="utf-8")) if p["type"] != a.type]
out = old + pts
json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(f"{a.type}: {len(pts)}곳 저장 (좌표 없음/이상 {skip}곳 제외) → 전체 {len(out)}곳, {os.path.abspath(a.out)}")
