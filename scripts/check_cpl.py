#!/usr/bin/env python3
"""Check the JLC placement file against JLC's own package models.

    <KiCad python> scripts/check_cpl.py

For every CPL row whose part is in scripts/jlc_packages.json (the EasyEDA pad centres JLC
places with), put that model where JLC would and require each of its pads to land on the
same-numbered board pad. Bottom parts are seen from below, unmirrored, and turned CCW in
that view (JLC convention since 2022-07, as in JLCKicadTools). This catches a wrong
rotation, a reversed diode/LED and a shifted origin.
"""
import csv
import json
import math
import os
import sys

import pcbnew

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = json.load(open(os.path.join(PROJ, 'scripts', 'jlc_packages.json'), encoding='utf8'))['parts']
# EasyEDA pad number -> KiCad pad number where the two libraries number differently
PAD_MAP = {'C2287': {'1': '2', '2': '1'},      # KT-0603Y: EasyEDA pad 2 = K
           'C8461': {'1': '2', '2': '1'}}      # 2EDGV: identical pins, model turned 180
# Unpolarised socket rows on CM1: any socket pin may land on any Cmod pin of its row
SOCKET = {'JS1': range(1, 25), 'JS2': range(25, 49)}
TOL = {}
# Parts without a package model whose placement was checked by eye in JLC's preview instead.
# Add the model (tools/jlcpcb/easyeda_pads.py) to replace an entry with a real check.
PREVIEW_CHECKED = {}


def main():
    b = pcbnew.LoadBoard(os.path.join(PROJ, 'hardware', 'pulse_gate_8ch_1u.kicad_pcb'))
    fab = os.path.join(PROJ, 'fab')
    lcsc = {}
    for row in csv.DictReader(open(os.path.join(fab, 'BOM_jlcpcb.csv'), encoding='utf-8-sig')):
        for r in row['Designator'].split(','):
            lcsc[r] = row['LCSC Part #']
    cm = {p.GetNumber(): p.GetPosition() for p in b.FindFootprintByReference('CM1').Pads()}
    checked, bad, missing, preview = 0, [], set(), set()
    for row in csv.DictReader(open(os.path.join(fab, 'CPL_jlcpcb.csv'), encoding='utf-8-sig')):
        ref, lc = row['Designator'], lcsc[row['Designator']]
        if lc not in PKG:
            # 2-pad parts match KiCad (see gen_pcb.py JLC); anything with more pads needs JLC's model
            if lc in PREVIEW_CHECKED:
                preview.add(lc)
            elif ref not in SOCKET and len(b.FindFootprintByReference(ref).Pads()) > 2:
                missing.add(f'{ref} ({lc})')
            continue
        X, Y, R = float(row['Mid X']), float(row['Mid Y']), math.radians(float(row['Rotation']))
        bot = row['Layer'] == 'Bottom'
        if ref in SOCKET:
            cand = [cm[str(n)] for n in SOCKET[ref]]
        else:
            kp = {p.GetNumber(): p.GetPosition() for p in b.FindFootprintByReference(ref).Pads()}
        worst = 0.0
        for num, (ex, ey) in PKG[lc]['pads'].items():
            ey = -ey                                  # to Y up, as the CPL
            u = (-X if bot else X) + ex * math.cos(R) - ey * math.sin(R)
            v = Y + ex * math.sin(R) + ey * math.cos(R)
            bx, by = (-u if bot else u), -v           # back to board coordinates (Y down)
            if ref in SOCKET:
                p = min(cand, key=lambda q: math.hypot(bx - pcbnew.ToMM(q.x), by - pcbnew.ToMM(q.y)))
            else:
                p = kp[PAD_MAP.get(lc, {}).get(num, num)]
            worst = max(worst, math.hypot(bx - pcbnew.ToMM(p.x), by - pcbnew.ToMM(p.y)))
        checked += 1
        if worst > TOL.get(lc, 0.3):
            bad.append(f'{ref} ({lc}, {row["Layer"]}, {row["Rotation"]} deg): pad off by {worst:.2f} mm')
    print(f'CPL check: {checked} placements against JLC package models, {len(bad)} wrong')
    for m in bad:
        print('  ' + m)
    for lc in sorted(preview):
        print(f'  {lc}: no package model; {PREVIEW_CHECKED[lc]}')
    for m in sorted(missing):
        print(f'  {m}: no JLC package model in scripts/jlc_packages.json (tools/jlcpcb/easyeda_pads.py)')
    if bad or missing or not checked:
        sys.exit(1)


if __name__ == '__main__':
    main()
