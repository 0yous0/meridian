"""Developer tool: rasterise Natural Earth 110m country polygons (public domain) into a compact
region grid shipped as data/maps/world.json. Not needed to play.
Usage: python tools/bake_world.py path/to/ne_110m_admin_0_countries.geojson"""
import json
import math
import sys

W, H = 200, 80
LAT_TOP, LAT_SPAN = 84.0, 142.0


def inside(x, y, ring):
    c = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            c = not c
        j = i
    return c


def main(path):
    feats = json.load(open(path, encoding="utf-8"))["features"]
    polys = []
    for f in feats:
        g = f["geometry"]
        name = f["properties"].get("NAME_EN") or f["properties"]["NAME"]
        parts = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in parts:
            outer = poly[0]
            xs, ys = [p[0] for p in outer], [p[1] for p in outer]
            polys.append((name, outer, poly[1:], min(xs), max(xs), min(ys), max(ys)))
    grid = [[-1] * W for _ in range(H)]
    names = []
    for y in range(H):
        lat = LAT_TOP - (y + 0.5) * LAT_SPAN / H
        for x in range(W):
            lon = -180 + (x + 0.5) * 360 / W
            for name, outer, holes, x0, x1, y0, y1 in polys:
                if lon < x0 or lon > x1 or lat < y0 or lat > y1:
                    continue
                if inside(lon, lat, outer) and not any(inside(lon, lat, h) for h in holes):
                    if name not in names:
                        names.append(name)
                    grid[y][x] = names.index(name)
                    break
    N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))

    def comps(cells):
        cells, out = set(cells), []
        while cells:
            s = cells.pop()
            comp, st = [s], [s]
            while st:
                cx, cy = st.pop()
                for dx, dy in N4:
                    n = (cx + dx, cy + dy)
                    if n in cells:
                        cells.remove(n)
                        comp.append(n)
                        st.append(n)
            out.append(comp)
        return out

    by = {}
    for y in range(H):
        for x in range(W):
            if grid[y][x] >= 0:
                by.setdefault(grid[y][x], []).append((x, y))
    # regions: (name, cells)
    regs = []
    for ci, cells in by.items():
        cs = sorted(comps(cells), key=len, reverse=True)
        main_c = cs[0]
        mx = sum(p[0] for p in main_c) / len(main_c)
        my = sum(p[1] for p in main_c) / len(main_c)
        for k, comp in enumerate(cs):
            if len(comp) < 5:
                continue
            nm = names[ci]
            if k > 0:
                cx = sum(p[0] for p in comp) / len(comp)
                cy = sum(p[1] for p in comp) / len(comp)
                d = ("North" if cy < my - 3 else "South" if cy > my + 3 else "") + ("-East" if cx > mx + 3 else "-West" if cx < mx - 3 else "")
                nm = f"{d.strip('-') or 'Outer'} {nm}"
            regs.append([nm, comp])
    # split big regions with deterministic k-means
    final = []
    for nm, cells in regs:
        if len(cells) <= 135:
            final.append((nm, cells))
            continue
        k = max(2, round(len(cells) / 95))
        cent = [cells[0]]
        for _ in range(k - 1):
            cent.append(max(cells, key=lambda c: min((c[0] - q[0]) ** 2 + (c[1] - q[1]) ** 2 for q in cent)))
        for _ in range(8):
            groups = [[] for _ in cent]
            for c in cells:
                groups[min(range(k), key=lambda i: (c[0] - cent[i][0]) ** 2 + (c[1] - cent[i][1]) ** 2)].append(c)
            cent = [(sum(p[0] for p in g) / len(g), sum(p[1] for p in g) / len(g)) if g else cent[i] for i, g in enumerate(groups)]
        mx = sum(c[0] for c in cells) / len(cells)
        my = sum(c[1] for c in cells) / len(cells)
        rx = (max(c[0] for c in cells) - min(c[0] for c in cells)) / 2 or 1
        ry = (max(c[1] for c in cells) - min(c[1] for c in cells)) / 2 or 1
        for g, c in zip(groups, cent):
            if len(g) < 4:
                continue
            for sub in comps(g):
                if len(sub) < 4:
                    continue
                dx, dy = (c[0] - mx) / rx, (c[1] - my) / ry
                v = "North" if dy < -0.3 else "South" if dy > 0.3 else ""
                h = "East" if dx > 0.3 else "West" if dx < -0.3 else ""
                lab = (v + ("-" if v and h else "") + h) or "Central"
                final.append((f"{lab} {nm}", sub))
    # unique names
    seen, out = {}, []
    for nm, cells in final:
        seen[nm] = seen.get(nm, 0) + 1
        roman = ["", "", " II", " III", " IV", " V", " VI", " VII"][min(seen[nm], 7)]
        out.append([nm + roman, cells])
    flat = [-1] * (W * H)
    for i, (nm, cells) in enumerate(out):
        for x, y in cells:
            flat[y * W + x] = i
    json.dump({"w": W, "h": H, "lat_top": LAT_TOP, "lat_span": LAT_SPAN, "names": [o[0] for o in out],
               "grid": flat}, open("data/maps/world.json", "w"), separators=(",", ":"))
    print(len(out), "regions;", sum(1 for v in flat if v >= 0), "land cells")


if __name__ == "__main__":
    main(sys.argv[1])
