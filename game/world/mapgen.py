"""Procedural world generation: terrain, rivers, regions, adjacency and sea links.

Pure Python (no pygame) so it can be unit-tested and run headless. The world is
fully determined by its seed, which is what makes saves small and reliable.
"""
from __future__ import annotations

import heapq
import json
import math
import random
from dataclasses import dataclass

from game import config as C
from game.core.util import asset_path, fbm_grid, place_name, dist
from game.world.region import Region

_N4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
_N8 = _N4 + ((1, 1), (-1, -1), (1, -1), (-1, 1))


@dataclass
class MapData:
    seed: int
    w: int
    h: int
    elev: list
    terrain: list            # rows of terrain id or None (sea)
    region_of: list          # flat list: region id or -1
    rivers: list             # list of polylines in cell coordinates
    regions: list
    biome: list = None       # rows of biome id or None (sea)
    kind: str = "random"

    def region_at(self, cx: int, cy: int) -> int:
        if 0 <= cx < self.w and 0 <= cy < self.h:
            return self.region_of[cy * self.w + cx]
        return -1


def _components(land: set, w: int):
    seen, comps = set(), []
    for start in land:
        if start in seen:
            continue
        comp, stack = [], [start]
        seen.add(start)
        while stack:
            x, y = stack.pop()
            comp.append((x, y))
            for dx, dy in _N4:
                n = (x + dx, y + dy)
                if n in land and n not in seen:
                    seen.add(n)
                    stack.append(n)
        comps.append(comp)
    return comps


def _biome_for(lat: float, m: float) -> str:
    if lat > 66:
        return "tundra"
    if lat > 54:
        return "taiga" if m > 0.36 else "steppe"
    if lat > 36:
        return "temperate" if m > 0.42 else "steppe"
    if lat > 23:
        return "desert" if m < 0.32 else ("temperate" if m > 0.52 else "steppe")
    return "jungle" if m > 0.58 else ("desert" if m < 0.3 else "savanna")


def _classify(w, h, land, elev, moist, lat_of, q_hills, q_mount):
    terrain = [[None] * w for _ in range(h)]
    biome = [[None] * w for _ in range(h)]
    for x, y in land:
        e, m = elev[y][x], moist[y][x]
        b = _biome_for(lat_of(y), m)
        biome[y][x] = b
        if e >= q_mount:
            t = "mountain"
        elif e >= q_hills:
            t = "hills"
        elif b == "desert":
            t = "desert"
        elif b in ("jungle", "taiga") or (b == "temperate" and m > 0.6):
            t = "forest"
        else:
            t = "plains"
        terrain[y][x] = t
    return terrain, biome


def generate_map(seed: int, kind: str = "random") -> MapData:
    """kind: 'random' (new world each seed), 'world' (real Earth), 'island' (tutorial)."""
    rng = random.Random(seed)
    if kind == "world":
        return _generate_world(seed, rng)
    if kind == "island":
        w, h, land_frac, target, scale, sea = C.TUTORIAL_W, C.TUTORIAL_H, 0.40, 9, 26, 6
    else:
        w, h, land_frac, target, scale, sea = C.GRID_W, C.GRID_H, C.LAND_FRACTION, C.TARGET_REGIONS, 46, C.SEA_LINK_RANGE
    elev = fbm_grid(rng, w, h, scale, 5 if kind != "island" else 4)
    moist = fbm_grid(rng, w, h, 30, 4)
    for y in range(h):
        for x in range(w):
            edge = min(x, y, w - 1 - x, h - 1 - y) / ((0.14 if kind != "island" else 0.3) * min(w, h))
            edge = max(0.0, min(1.0, edge))
            elev[y][x] -= (1 - edge * edge * (3 - 2 * edge)) * (0.55 if kind != "island" else 0.8)
    flat = sorted(v for row in elev for v in row)
    thr = flat[int(len(flat) * (1 - land_frac))]
    land = {(x, y) for y in range(h) for x in range(w) if elev[y][x] >= thr}
    comps = sorted((c for c in _components(land, w) if len(c) >= C.MIN_ISLAND_CELLS), key=len, reverse=True)
    if kind == "island":
        comps = comps[:1]
    land = {c for comp in comps for c in comp}
    land_elev = sorted(elev[y][x] for x, y in land)
    q_hills = land_elev[int(len(land_elev) * 0.72)]
    q_mount = land_elev[int(len(land_elev) * 0.89)]
    lat_of = lambda y: abs(y / h - 0.5) * 2 * 80
    terrain, biome = _classify(w, h, land, elev, moist, lat_of, q_hills, q_mount)
    avg = len(land) / target
    seeds = []
    for comp in comps:
        n = max(1, round(len(comp) / avg))
        first = rng.choice(comp)
        chosen = [first]
        mind = [dist(c, first) for c in comp]
        for _ in range(n - 1):
            best = max(range(len(comp)), key=lambda i: mind[i] * (0.85 + 0.3 * rng.random()))
            chosen.append(comp[best])
            p = comp[best]
            mind = [min(m, dist(c, p)) for m, c in zip(mind, comp)]
        seeds.extend(chosen)
    owner = _grow_regions(rng, w, h, terrain, seeds)
    return _finalise(seed, rng, w, h, elev, terrain, biome, owner, None, kind, sea)


def _grow_regions(rng, w, h, terrain, seeds) -> list:
    """Randomised Dijkstra growth: mountains act as natural borders."""
    owner = [-1] * (w * h)
    heap = [(0.0, rid, sy * w + sx) for rid, (sx, sy) in enumerate(seeds)]
    heapq.heapify(heap)
    while heap:
        c, rid, idx = heapq.heappop(heap)
        if owner[idx] != -1:
            continue
        owner[idx] = rid
        x, y = idx % w, idx // w
        for dx, dy in _N4:
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and terrain[ny][nx] and owner[ny * w + nx] == -1:
                step = 1 + rng.random() * 0.9 + (1.4 if terrain[ny][nx] == "mountain" else 0)
                heapq.heappush(heap, (c + step, rid, ny * w + nx))
    return owner


# Hand-placed geography so the real world looks like the real world: (lon, lat, rx, ry, strength)
_MOUNTAINS = [(88, 32, 16, 5, .55), (-70, -20, 3.5, 24, .6), (-112, 45, 5, 18, .5), (10, 46, 6, 2.5, .55), (60, 58, 2.5, 10, .45),
              (44, 42, 6, 2, .5), (-3, 32, 10, 2.5, .45), (52, 32, 7, 5, .4), (38, 9, 4, 4, .45), (-80, 38, 4, 8, .35),
              (12, 63, 4, 8, .4), (85, 44, 12, 3, .5), (148, -30, 2.5, 12, .4), (-103, 22, 5, 8, .4), (68, 35, 6, 3, .45)]
_MOIST = [(10, 23, 26, 8, -.5), (46, 24, 12, 8, -.5), (103, 43, 12, 6, -.45), (134, -25, 14, 9, -.5), (22, -24, 8, 6, -.4),
          (71, 27, 6, 4, -.35), (-70, -30, 4, 10, -.35), (-112, 34, 9, 7, -.35), (62, 40, 10, 6, -.35), (-62, -4, 14, 9, .55),
          (22, 0, 9, 7, .55), (105, 10, 14, 10, .45), (115, -2, 12, 6, .45), (-85, 35, 8, 8, .3), (5, 48, 10, 6, .25),
          (88, 24, 6, 4, .45), (-85, 12, 6, 4, .45), (30, 8, 10, 6, -.2)]


def _gauss(lon, lat, spec):
    cx, cy, rx, ry, k = spec
    return k * math.exp(-(((lon - cx) / rx) ** 2 + ((lat - cy) / ry) ** 2))


def _generate_world(seed, rng) -> MapData:
    with open(asset_path("data", "maps", "world.json"), "r", encoding="utf-8") as fh:
        wd = json.load(fh)
    w, h = wd["w"], wd["h"]
    grid, names = wd["grid"], wd["names"]
    noise = fbm_grid(rng, w, h, 18, 4)
    moist_n = fbm_grid(rng, w, h, 22, 3)
    lat_of_exact = lambda y: wd["lat_top"] - (y + 0.5) * wd["lat_span"] / h
    elev = [[0.0] * w for _ in range(h)]
    moist = [[0.0] * w for _ in range(h)]
    land = set()
    for y in range(h):
        lat = lat_of_exact(y)
        for x in range(w):
            lon = -180 + (x + 0.5) * 360 / w
            e = noise[y][x] * 0.45 + sum(_gauss(lon, lat, m) for m in _MOUNTAINS) + 0.1
            elev[y][x] = e
            moist[y][x] = max(0.0, min(1.0, 0.12 + moist_n[y][x] * 0.66 + sum(_gauss(lon, lat, m) for m in _MOIST)))
            if grid[y * w + x] >= 0:
                land.add((x, y))
    terrain, biome = _classify(w, h, land, elev, moist, lambda y: abs(lat_of_exact(y)), 0.5, 0.68)
    # compact region ids (the baked grid is already contiguous 0..n-1)
    owner = list(grid)
    return _finalise(seed, rng, w, h, elev, terrain, biome, owner, names, "world", 9)


def _finalise(seed, rng, w, h, elev, terrain, biome, owner, names, kind, sea_range) -> MapData:
    def cells_by_region():
        d = {}
        for i, r in enumerate(owner):
            if r >= 0:
                d.setdefault(r, []).append((i % w, i // w))
        return d

    by = cells_by_region()
    min_cells = C.MIN_REGION_CELLS if kind != "world" else 4
    for rid, cells in sorted(by.items(), key=lambda kv: len(kv[1])):
        if len(cells) >= min_cells:
            continue
        votes = {}
        for x, y in cells:
            for dx, dy in _N4:
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h:
                    o = owner[ny * w + nx]
                    if o >= 0 and o != rid:
                        votes[o] = votes.get(o, 0) + 1
        if votes:
            target = max(votes, key=votes.get)
            for x, y in cells:
                owner[y * w + x] = target
    by = cells_by_region()
    remap = {old: new for new, old in enumerate(sorted(by))}
    owner = [remap.get(r, -1) if r >= 0 else -1 for r in owner]
    old_names = names
    by = cells_by_region()
    inv = {v: k for k, v in remap.items()}
    regions, used = [], set()
    for rid in sorted(by):
        cells = by[rid]
        name = old_names[inv[rid]] if old_names else place_name(rng)
        while name in used:
            name = place_name(rng)
        used.add(name)
        reg = Region(rid, name)
        reg.cells = cells
        cx = sum(c[0] for c in cells) / len(cells)
        cy = sum(c[1] for c in cells) / len(cells)
        reg.center = min(cells, key=lambda c: (c[0] - cx) ** 2 + (c[1] - cy) ** 2)
        counts, bcounts = {}, {}
        for x, y in cells:
            counts[terrain[y][x]] = counts.get(terrain[y][x], 0) + 1
            bcounts[biome[y][x]] = bcounts.get(biome[y][x], 0) + 1
        reg.terrain = max(counts, key=counts.get)
        reg.biome = "alpine" if reg.terrain == "mountain" else max(bcounts, key=bcounts.get)
        reg.fertility = (sum(C.TERRAIN[terrain[y][x]]["fert"] for x, y in cells) / len(cells)) * C.BIOMES[reg.biome]["fert"]
        regions.append(reg)

    coast_cells = {r.id: [] for r in regions}
    for reg in regions:
        for x, y in reg.cells:
            for dx, dy in _N4:
                nx, ny = x + dx, y + dy
                if not (0 <= nx < w and 0 <= ny < h) or terrain[ny][nx] is None:
                    coast_cells[reg.id].append((x, y))
                    break
                o = owner[ny * w + nx]
                if o != reg.id and o >= 0:
                    regions[reg.id].neighbors.add(o)
        reg.coastal = len(coast_cells[reg.id]) > 0
    for reg in regions:
        for n in list(reg.neighbors):
            regions[n].neighbors.add(reg.id)

    land = {(x, y) for y in range(h) for x in range(w) if terrain[y][x]}
    rivers, river_cells = [], set()
    highs = sorted(land, key=lambda c: -elev[c[1]][c[0]])[:90]
    rng.shuffle(highs)
    for start in highs[:40]:
        if len(rivers) >= (14 if kind != "island" else 3) or start in river_cells:
            continue
        path, seen, cur, ok = [start], {start}, start, False
        for _ in range(90):
            best, be = None, elev[cur[1]][cur[0]]
            for dx, dy in _N8:
                n = (cur[0] + dx, cur[1] + dy)
                if n in seen or not (0 <= n[0] < w and 0 <= n[1] < h):
                    continue
                if terrain[n[1]][n[0]] is None:
                    best, ok = n, True
                    break
                if elev[n[1]][n[0]] < be:
                    best, be = n, elev[n[1]][n[0]]
            if best is None or ok:
                break
            path.append(best)
            seen.add(best)
            cur = best
        if ok and len(path) >= 8:
            rivers.append(path)
            river_cells.update(path)
    per_region = {}
    for x, y in river_cells:
        r = owner[y * w + x]
        if r >= 0:
            per_region[r] = per_region.get(r, 0) + 1
    for r, n in per_region.items():
        if n >= 3:
            regions[r].river = True
    for reg in regions:
        if rng.random() < 0.48:
            reg.resource = rng.choice(C.RESOURCE_BY_TERRAIN[reg.terrain])
    _build_sea_links(regions, coast_cells, rng, sea_range)
    return MapData(seed, w, h, elev, terrain, owner, rivers, regions, biome, kind)


def _build_sea_links(regions, coast_cells, rng, sea_range) -> None:
    """Link coastal regions across narrow water; guarantee a connected world."""
    sample = {rid: (rng.sample(c, min(len(c), 14)) if c else []) for rid, c in coast_cells.items()}
    cand = []
    for a in regions:
        for b in regions:
            if b.id <= a.id or b.id in a.neighbors or not sample[a.id] or not sample[b.id]:
                continue
            d = min(dist(p, q) for p in sample[a.id] for q in sample[b.id])
            cand.append((d, a.id, b.id))
    cand.sort()
    count = {r.id: 0 for r in regions}
    for d, a, b in cand:
        if d > sea_range:
            break
        if count[a] < 3 and count[b] < 3:
            regions[a].sea_links.add(b)
            regions[b].sea_links.add(a)
            count[a] += 1
            count[b] += 1
    # union-find connectivity guarantee
    parent = list(range(len(regions)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for r in regions:
        for n in r.neighbors | r.sea_links:
            parent[find(r.id)] = find(n)
    for d, a, b in cand:
        if find(a) != find(b):
            regions[a].sea_links.add(b)
            regions[b].sea_links.add(a)
            parent[find(a)] = find(b)
