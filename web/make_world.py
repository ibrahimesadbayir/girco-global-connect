"""Giriş haritasının ülke şekillerini üretir: web/public/world-110m.json.

  python -m web.make_world <world-atlas>/countries-110m.json

Kaynak: world-atlas 2.0.2 (Mike Bostock, ISC) — Natural Earth 1:110m (kamu malı) tabanlı TopoJSON.
Tarayıcıda d3/topojson yok: şekiller burada bir kez Mercator'a izdüşürülüp SVG path olarak yazılır.
Sayfa (index.html) şehirleri aynı formülle izdüşürür: x = (lon+180)/360·W, y = (m(LAT_TOP) − m(lat))·W/2π.
Antarktika atılır; enlem 78…−56 arası kırpılır (SVG viewBox). Çıktı repoda durur, yeniden üretmek gerekmez.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

OUT = Path(__file__).with_name("public") / "world-110m.json"
W = 1000.0
LAT_TOP, LAT_BOT = 78.0, -56.0


def merc(lat: float) -> float:
    lat = max(-85.0, min(85.0, lat))
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def project(lon: float, lat: float) -> tuple[float, float]:
    return (lon + 180) / 360 * W, (merc(LAT_TOP) - merc(lat)) * W / (2 * math.pi)


def decode_arcs(topo: dict) -> list[list[tuple[float, float]]]:
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    out = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx; y += dy
            pts.append((x * sx + tx, y * sy + ty))
        out.append(pts)
    return out


def ring(arcs: list, idx: list[int]) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for i in idx:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts.extend(a[1:] if pts else a)
    return pts


def area(pts: list[tuple[float, float]]) -> float:
    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1])) / 2


def centroid(pts: list[tuple[float, float]]) -> tuple[float, float]:
    a = area(pts) or 1e-9
    cx = sum((x0 + x1) * (x0 * y1 - x1 * y0) for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))
    cy = sum((y0 + y1) * (x0 * y1 - x1 * y0) for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))
    return cx / (6 * a), cy / (6 * a)


def path(rings: list[list[tuple[float, float]]]) -> str:
    parts = []
    for r in rings:
        seq, last = [], None
        for x, y in r:
            p = (round(x, 1), round(y, 1))
            if p != last:
                seq.append(p); last = p
        if len(seq) < 3:
            continue
        parts.append("M" + "L".join(f"{x:g} {y:g}" for x, y in seq) + "Z")
    return "".join(parts)


def main(src: str) -> None:
    topo = json.loads(Path(src).read_text())
    arcs = decode_arcs(topo)
    countries = []
    for g in topo["objects"]["countries"]["geometries"]:
        if g.get("id") in (None, "010"):          # Antarktika
            continue
        polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]] if g["type"] == "Polygon" else []
        rings_px, biggest = [], (0.0, None)
        for poly in polys:
            for k, idx in enumerate(poly):
                px = [project(lon, lat) for lon, lat in ring(arcs, idx)]
                rings_px.append(px)
                if k == 0 and abs(area(px)) > biggest[0]:
                    biggest = (abs(area(px)), px)
        d = path(rings_px)
        if not d:
            continue
        cx, cy = centroid(biggest[1])
        countries.append({"id": g["id"], "name": g["properties"]["name"], "c": [round(cx, 1), round(cy, 1)], "d": d})
    h = round((merc(LAT_TOP) - merc(LAT_BOT)) * W / (2 * math.pi), 1)
    OUT.write_text(json.dumps({
        "source": "world-atlas 2.0.2 (ISC) · Natural Earth 1:110m (kamu malı)",
        "projection": {"type": "mercator", "width": W, "height": h, "lat_top": LAT_TOP, "lat_bottom": LAT_BOT},
        "countries": countries,
    }, ensure_ascii=False, separators=(",", ":")))
    print(f"{OUT} · {len(countries)} ülke · {OUT.stat().st_size // 1024} KB · {W:g}×{h:g}")


if __name__ == "__main__":
    main(sys.argv[1])
