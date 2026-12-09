"""Small grid router for gen_pcb.py (runs under KiCad's bundled Python, needs numpy).

Copper is rasterised at RES mm per cell into one int32 owner map per copper layer
(0 = free, >0 = net code, -1 = two nets overlap). A route for net k may only use
cells whose dilated other-net copper is clear. Pads are rasterised as their
bounding boxes, which is conservative. Routes are 8-connected A* on a window
around the terminals; layer changes cost VIA_COST and need a via-sized clear disk
on every copper layer. KiCad DRC remains the authority: this router only has to
produce geometry that DRC then confirms.
"""
import heapq
import math

import numpy as np

RES = 0.05
VIA_COST = 30.0


class Grid:
    def __init__(self, width, height, layers, edge_margin):
        self.nx = int(math.ceil(width / RES)) + 1
        self.ny = int(math.ceil(height / RES)) + 1
        self.layers = list(layers)
        self.own = {l: np.zeros((self.ny, self.nx), np.int32) for l in self.layers}
        self.keep = {l: np.zeros((self.ny, self.nx), bool) for l in self.layers}
        m = int(round(edge_margin / RES))
        for l in self.layers:
            k = self.keep[l]
            k[:m, :] = k[-m:, :] = True
            k[:, :m] = k[:, -m:] = True

    # ---- coordinates -------------------------------------------------------
    def ij(self, x, y):
        return int(round(y / RES)), int(round(x / RES))

    def xy(self, i, j):
        return round(j * RES, 4), round(i * RES, 4)

    # ---- rasterisation ------------------------------------------------------
    def _mark(self, layer, net, sl):
        a = self.own[layer][sl]
        conflict = (a != 0) & (a != net)
        a[a == 0] = net
        a[conflict] = -1

    def rect(self, layer, net, x0, y0, x1, y1):
        i0, j0 = self.ij(min(x0, x1), min(y0, y1))
        i1, j1 = self.ij(max(x0, x1), max(y0, y1))
        i0, j0 = max(i0, 0), max(j0, 0)
        sl = (slice(i0, i1 + 1), slice(j0, j1 + 1))
        if net is None:
            self.keep[layer][sl] = True
        else:
            self._mark(layer, net, sl)

    def disk(self, layer, net, x, y, r):
        i0, j0 = self.ij(x - r, y - r)
        i1, j1 = self.ij(x + r, y + r)
        i0, j0 = max(i0, 0), max(j0, 0)
        ii, jj = np.mgrid[i0:i1 + 1, j0:j1 + 1]
        m = (ii * RES - y) ** 2 + (jj * RES - x) ** 2 <= r * r
        sub = self.own[layer][i0:i1 + 1, j0:j1 + 1]
        if net is None:
            self.keep[layer][i0:i1 + 1, j0:j1 + 1] |= m
            return
        conflict = m & (sub != 0) & (sub != net)
        sub[m & (sub == 0)] = net
        sub[conflict] = -1

    def segment(self, layer, net, a, b, half):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / (RES * 0.7)))
        for t in range(n + 1):
            self.disk(layer, net, a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n, half)

    # ---- routing -----------------------------------------------------------
    def _blocked(self, layer, net, win, r):
        (i0, i1, j0, j1) = win
        p = int(math.ceil(r / RES))
        I0, I1, J0, J1 = max(i0 - p, 0), min(i1 + p, self.ny), max(j0 - p, 0), min(j1 + p, self.nx)
        o = self.own[layer][I0:I1, J0:J1]
        other = (o != 0) & (o != net)
        out = np.zeros_like(other)
        rr = r / RES
        for di in range(-p, p + 1):
            for dj in range(-p, p + 1):
                if di * di + dj * dj > rr * rr:
                    continue
                src = other[max(di, 0):other.shape[0] + min(di, 0), max(dj, 0):other.shape[1] + min(dj, 0)]
                out[max(-di, 0):out.shape[0] + min(-di, 0), max(-dj, 0):out.shape[1] + min(-dj, 0)] |= src
        out |= self.keep[layer][I0:I1, J0:J1]
        return out[i0 - I0:i1 - I0, j0 - J0:j1 - J0]

    def route(self, net, starts, targets, layers, half, clear, via_r, window, via_layers=None):
        """starts/targets: lists of (layer, x, y). Returns list of (layer, [(x,y)...]) runs and via
        positions, or None. window = (x0, y0, x1, y1) in mm."""
        x0, y0, x1, y1 = window
        i0, j0 = self.ij(max(x0, 0), max(y0, 0))
        i1, j1 = self.ij(x1, y1)
        i1, j1 = min(i1 + 1, self.ny), min(j1 + 1, self.nx)
        win = (i0, i1, j0, j1)
        free = {l: ~self._blocked(l, net, win, half + clear) for l in layers}
        vok = None
        if len(layers) > 1:
            vok = np.ones((i1 - i0, j1 - j0), bool)
            for l in (via_layers or self.layers):
                vok &= ~self._blocked(l, net, win, via_r + clear)
        tset = set()
        for l, x, y in targets:
            i, j = self.ij(x, y)
            if i0 <= i < i1 and j0 <= j < j1 and l in layers:
                tset.add((l, i - i0, j - j0))
        if not tset:
            return None
        tl = [(l, i, j) for l, i, j in tset]
        tis = np.array([t[1] for t in tl]); tjs = np.array([t[2] for t in tl])

        def h(i, j):
            d = np.hypot(tis - i, tjs - j).min()
            return float(d)

        openq, came, g = [], {}, {}
        for l, x, y in starts:
            if l not in layers:
                continue
            i, j = self.ij(x, y)
            s = (l, i - i0, j - j0)
            if not (0 <= s[1] < i1 - i0 and 0 <= s[2] < j1 - j0):
                continue
            g[s] = 0.0
            heapq.heappush(openq, (h(s[1], s[2]), 0.0, s))
            came[s] = None
        moves = [(0, 1, 1.0), (1, 0, 1.0), (0, -1, 1.0), (-1, 0, 1.0),
                 (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
        H, W = i1 - i0, j1 - j0
        end = None
        n = 0
        while openq:
            f, gc, s = heapq.heappop(openq)
            if gc > g.get(s, 1e18) + 1e-9:
                continue
            if s in tset:
                end = s
                break
            n += 1
            if n > 2_500_000:
                break
            l, i, j = s
            for di, dj, c in moves:
                ni, nj = i + di, j + dj
                if not (0 <= ni < H and 0 <= nj < W):
                    continue
                ns = (l, ni, nj)
                if not free[l][ni, nj] and ns not in tset:
                    continue
                prev = came.get(s)
                turn = 0.0
                if prev is not None and prev[0] == l and (prev[1] - i, prev[2] - j) != (-di, -dj):
                    turn = 0.3
                ng = gc + c + turn
                if ng < g.get(ns, 1e18):
                    g[ns] = ng
                    came[ns] = s
                    heapq.heappush(openq, (ng + h(ni, nj), ng, ns))
            if vok is not None and vok[i, j]:
                for nl in layers:
                    if nl == l or not free[nl][i, j]:
                        continue
                    ns = (nl, i, j)
                    ng = gc + VIA_COST
                    if ng < g.get(ns, 1e18):
                        g[ns] = ng
                        came[ns] = s
                        heapq.heappush(openq, (ng + h(i, j), ng, ns))
        if end is None:
            return None
        path = []
        s = end
        while s is not None:
            path.append(s)
            s = came[s]
        path.reverse()
        runs, vias, cur = [], [], None
        for l, i, j in path:
            p = self.xy(i + i0, j + j0)
            if cur is None or cur[0] != l:
                if cur is not None:
                    vias.append(p)
                cur = (l, [p])
                runs.append(cur)
            else:
                cur[1].append(p)
        out = []
        for l, pts in runs:
            out.append((l, simplify(pts)))
        return out, vias


def simplify(pts):
    if len(pts) <= 2:
        return pts
    res = [pts[0]]
    for k in range(1, len(pts) - 1):
        a, b, c = res[-1], pts[k], pts[k + 1]
        d1 = (round((b[0] - a[0]) / RES), round((b[1] - a[1]) / RES))
        d2 = (round((c[0] - b[0]) / RES), round((c[1] - b[1]) / RES))
        g1, g2 = math.gcd(abs(d1[0]), abs(d1[1])) or 1, math.gcd(abs(d2[0]), abs(d2[1])) or 1
        if (d1[0] // g1, d1[1] // g1) != (d2[0] // g2, d2[1] // g2):
            res.append(b)
    res.append(pts[-1])
    return res
