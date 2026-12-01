# -*- coding: utf-8 -*-
"""전국 행정동 경계 GeoJSON(vuski/admdongkor)에서 시·군·구 / 읍·면 목록(regions.json)을 만들어요.
사용: python make_regions.py HangJeongDong.geojson [--out regions.json]
출력: [{"name":"경상남도 의령군 부림면","lat":..,"lng":..}, ...]  (동은 넣지 않아요)"""
import json, re, sys, argparse, collections

ap = argparse.ArgumentParser()
ap.add_argument("geojson")
ap.add_argument("--out", default="regions.json")
a = ap.parse_args()

# 지금 주소(수거함 데이터)에서 쓰는 이름으로 맞춰요
SIDO = {"강원도": "강원특별자치도", "전라북도": "전북특별자치도"}

def center(geom):
    xs = ys = n = 0
    def walk(c):
        nonlocal xs, ys, n
        if c and isinstance(c[0], (int, float)):
            xs += c[0]; ys += c[1]; n += 1
        else:
            for x in c: walk(x)
    walk(geom["coordinates"])
    return (ys / n, xs / n) if n else (None, None)

def split_sgg(s):          # "수원시장안구" -> "수원시 장안구"
    m = re.match(r"^(.+?시)(.+구)$", s)
    return f"{m.group(1)} {m.group(2)}" if m else s

acc = collections.defaultdict(list)
for f in json.load(open(a.geojson, encoding="utf-8"))["features"]:
    p = f["properties"]
    t = p["adm_nm"].split()
    sido = SIDO.get(t[0], t[0])
    lat, lng = center(f["geometry"])
    if lat is None: continue
    if sido.startswith("세종"):                  # 세종: 시도 + (세종시) + 읍면동
        sgg, dong = None, t[-1]
    else:
        sgg, dong = split_sgg(t[1]), t[-1]
    base = " ".join([sido] + ([sgg] if sgg else []))
    acc[base].append((lat, lng))                 # 시도/시군구(구) 대표 좌표
    if re.search(r"[읍면]$", dong) and len(dong) > 1:
        acc[base + " " + dong].append((lat, lng))

out = []
for name, v in acc.items():
    out.append({"name": name,
                "lat": round(sum(x[0] for x in v) / len(v), 5),
                "lng": round(sum(x[1] for x in v) / len(v), 5)})
out.sort(key=lambda r: r["name"])
json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(len(out), "곳 저장 ->", a.out)
