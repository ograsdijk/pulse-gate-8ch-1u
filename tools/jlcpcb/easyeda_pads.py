#!/usr/bin/env python3
"""Pad centres of JLC's own (EasyEDA) package model for an LCSC part.

JLC places parts using the EasyEDA footprint behind each LCSC number, not your KiCad
footprint. This extracts that model's pad centres in mm, in the format used by
`<project>/scripts/jlc_packages.json` (and checked by `scripts/check_cpl.py`).

EasyEDA refuses scripted requests (HTTP 403), so fetch the JSON in a browser:

    https://easyeda.com/api/products/<LCSC>/components?version=6.4.19.5

save the page (or copy its text) and run:

    python easyeda_pads.py C37208 saved.json            # print the entry
    python easyeda_pads.py C37208 saved.json --add scripts/jlc_packages.json

Output: {"package": <EasyEDA package title>, "pads": {"<num>": [x_mm, y_mm], ...}},
pad centres relative to the package origin, EasyEDA axes (Y down, as KiCad).
"""
import argparse
import json
import sys

URL = 'https://easyeda.com/api/products/{}/components?version=6.4.19.5'
UNIT_MM = 0.254   # EasyEDA canvas unit = 10 mil


def pads_from_response(resp):
    pkg = resp['result']['packageDetail']
    ds = pkg['dataStr']
    ox, oy = float(ds['head']['x']), float(ds['head']['y'])
    pads = {}
    for shape in ds['shape']:
        if shape.startswith('PAD~'):
            f = shape.split('~')   # PAD~shape~x~y~w~h~layer~net~number~...
            pads[f[8]] = [round((float(f[2]) - ox) * UNIT_MM, 4), round((float(f[3]) - oy) * UNIT_MM, 4)]
    if not pads:
        raise SystemExit('no PAD shapes in the package data')
    return {'package': pkg['title'], 'pads': pads}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('lcsc', help='LCSC part number, e.g. C37208')
    ap.add_argument('json', nargs='?', default='-', help='saved API response (default: stdin)')
    ap.add_argument('--add', metavar='JLC_PACKAGES', help='insert/replace the entry in this jlc_packages.json')
    a = ap.parse_args()
    try:
        raw = sys.stdin.read() if a.json == '-' else open(a.json, encoding='utf-8').read()
        entry = pads_from_response(json.loads(raw))
    except (KeyError, ValueError) as e:
        raise SystemExit(f'not an EasyEDA component response ({e}); open {URL.format(a.lcsc)} and save it')
    print(json.dumps({a.lcsc: entry}))
    if a.add:
        db = json.load(open(a.add, encoding='utf-8'))
        db['parts'][a.lcsc] = entry
        with open(a.add, 'w', encoding='utf-8', newline='\n') as fh:
            json.dump(db, fh, indent=1, ensure_ascii=False)
            fh.write('\n')
        print(f'wrote {a.lcsc} to {a.add}')


if __name__ == '__main__':
    main()
