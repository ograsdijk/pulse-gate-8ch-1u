"""Independent isolation audit of hardware/pulse_gate_8ch_1u.kicad_pcb.

    "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" scripts/check_isolation.py

Reloads the board, refills every zone (a cached fill is not evidence), turns all
copper into polygons with KiCad's own TransformShapeToPolygon / filled-zone data,
rasterises them per domain at 0.05 mm, and measures the gaps:

  island n  <-> FPGA domain      >= 7.95 mm  (design 8.1 mm at the ISOW7721 pads)
  island n  <-> island m         >= 3.50 mm  (design 4.0 mm)
  BNC body n <-> FPGA domain     >= 7.95 mm
  BNC body n <-> island n, same layer >= 0.45 mm (post clearance 0.5 mm)

Distances are measured in plan view across all copper layers merged, except the
body-vs-own-island check, which is per layer. The 0.05 mm raster limits accuracy
to about +-0.07 mm, which the thresholds allow for. Prints every measurement and
exits nonzero on any failure.
"""
import os
import sys

import numpy as np
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(os.path.dirname(HERE), 'hardware', 'pulse_gate_8ch_1u.kicad_pcb')
RES = 0.05
W, H = 385.0, 40.0
NX, NY = int(W / RES) + 2, int(H / RES) + 2
CU = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]


def domain(net):
    if not net:
        return None
    parts = net.strip('/').split('/')
    if parts[0].startswith('CH') and len(parts) == 2:
        n = int(parts[0][2:])
        if parts[1].startswith('F_'):          # channel-sheet nets on the FPGA side (indicators)
            return 'fpga'
        return f'body{n}' if parts[1] == 'BNC_BODY' else f'isl{n}'
    if net.startswith('unconnected-'):
        return None
    return 'fpga'


def fill_poly(mask, pts):
    """Even-odd scanline fill of one closed outline (list of (x, y) in mm)."""
    if len(pts) < 3:
        return
    xs = np.array([p[0] for p in pts]) / RES
    ys = np.array([p[1] for p in pts]) / RES
    x2, y2 = np.roll(xs, -1), np.roll(ys, -1)
    i0, i1 = max(int(np.floor(ys.min())), 0), min(int(np.ceil(ys.max())), NY - 1)
    for i in range(i0, i1 + 1):
        yc = i + 0.5
        m = ((ys <= yc) & (y2 > yc)) | ((y2 <= yc) & (ys > yc))
        if not m.any():
            continue
        xi = np.sort(xs[m] + (yc - ys[m]) * (x2[m] - xs[m]) / (y2[m] - ys[m]))
        for a, b in zip(xi[0::2], xi[1::2]):
            j0, j1 = max(int(np.ceil(a - 0.5)), 0), min(int(np.floor(b - 0.5)), NX - 1)
            if j1 >= j0:
                mask[i, j0:j1 + 1] ^= True


def raster(sps):
    mask = np.zeros((NY, NX), bool)
    for k in range(sps.OutlineCount()):
        outline = sps.Outline(k)
        pts = [(pcbnew.ToMM(outline.CPoint(q).x), pcbnew.ToMM(outline.CPoint(q).y)) for q in range(outline.PointCount())]
        fill_poly(mask, pts)
    return mask


def dilate(mask, r):
    """Euclidean dilation by r mm via FFT convolution with a disk."""
    if not mask.any():
        return mask
    ii, jj = np.nonzero(mask)
    p = int(np.ceil(r / RES)) + 2
    i0, i1 = max(ii.min() - p, 0), min(ii.max() + p + 1, NY)
    j0, j1 = max(jj.min() - p, 0), min(jj.max() + p + 1, NX)
    sub = mask[i0:i1, j0:j1].astype(float)
    k = np.arange(-p, p + 1)
    disk = ((k[:, None] ** 2 + k[None, :] ** 2) * RES * RES <= r * r).astype(float)
    sh = (sub.shape[0] + disk.shape[0], sub.shape[1] + disk.shape[1])
    conv = np.fft.irfft2(np.fft.rfft2(sub, sh) * np.fft.rfft2(disk, sh), sh)
    conv = conv[p:p + sub.shape[0], p:p + sub.shape[1]] > 0.5
    out = np.zeros_like(mask)
    out[i0:i1, j0:j1] = conv
    return out


def main():
    board = pcbnew.LoadBoard(PCB)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    masks = {}   # (domain, layer) -> mask

    def add(dom, layer, sps):
        if dom is None:
            return
        m = raster(sps)
        key = (dom, layer)
        masks[key] = masks[key] | m if key in masks else m

    for fp in board.GetFootprints():
        for pad in fp.Pads():
            for layer in CU:
                if pad.IsOnLayer(layer):
                    sps = pcbnew.SHAPE_POLY_SET()
                    pad.TransformShapeToPolygon(sps, layer, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
                    add(domain(pad.GetNetname()), layer, sps)
    for t in board.GetTracks():
        for layer in CU:
            if t.IsOnLayer(layer):
                sps = pcbnew.SHAPE_POLY_SET()
                t.TransformShapeToPolygon(sps, layer, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
                add(domain(t.GetNetname()), layer, sps)
    for z in board.Zones():
        if z.GetIsRuleArea():
            continue
        for layer in CU:
            if z.IsOnLayer(layer):
                add(domain(z.GetNetname()), layer, z.GetFilledPolysList(layer))

    def merged(dom):
        out = None
        for (d, l), m in masks.items():
            if d == dom:
                out = m.copy() if out is None else out | m
        return out if out is not None else np.zeros((NY, NX), bool)

    fails = []

    def gap(a, b, need, label):
        # smallest radius at which a's dilation touches b, by bisection
        if not a.any() or not b.any():
            return
        lo, hi = 0.0, need + 2.0
        if (dilate(a, hi) & b).any():
            for _ in range(9):
                mid = (lo + hi) / 2
                if (dilate(a, mid) & b).any():
                    hi = mid
                else:
                    lo = mid
            d = hi
        else:
            d = float('inf')
        ok = d >= need
        print(f'  {"OK  " if ok else "FAIL"} {label}: {"> %.2f" % (need + 2) if d == float("inf") else "%.2f" % d} mm (need {need})')
        if not ok:
            fails.append(label)

    fpga = merged('fpga')
    isl = {n: merged(f'isl{n}') for n in range(8)}
    body = {n: merged(f'body{n}') for n in range(8)}
    print('island <-> FPGA domain')
    for n in range(8):
        gap(isl[n], fpga, 7.95, f'island {n} to FPGA')
        gap(body[n], fpga, 7.95, f'BNC body {n} to FPGA')
    print('island <-> neighbouring island')
    for n in range(7):
        gap(isl[n], isl[n + 1] | body[n + 1], 3.5, f'island {n} to island {n + 1}')
        gap(body[n], isl[n + 1], 3.5, f'BNC body {n} to island {n + 1}')
    print('BNC body <-> own island (per layer)')
    for n in range(8):
        worst = None
        for layer in CU:
            a, b = masks.get((f'body{n}', layer)), masks.get((f'isl{n}', layer))
            if a is None or b is None:
                continue
            lo, hi = 0.0, 1.0
            if not (dilate(a, hi) & b).any():
                continue
            for _ in range(8):
                mid = (lo + hi) / 2
                lo, hi = (lo, mid) if (dilate(a, mid) & b).any() else (mid, hi)
            worst = hi if worst is None else min(worst, hi)
        ok = worst is None or worst >= 0.45
        print(f'  {"OK  " if ok else "FAIL"} body {n} to island {n}: {"> 1.0" if worst is None else "%.2f" % worst} mm (need 0.45)')
        if not ok:
            fails.append(f'body {n}')
    print('FAIL' if fails else 'PASS')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
