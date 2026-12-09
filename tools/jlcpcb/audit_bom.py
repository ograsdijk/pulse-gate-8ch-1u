"""Audit JLC BOM/CPL coverage and optionally refresh live assembly stock."""
import argparse
import csv
import json
from datetime import datetime,timezone
from pathlib import Path


def refs(path,field):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        rows=list(csv.DictReader(stream))
    out=[]
    for row in rows:
        out.extend(x.strip() for x in row[field].split(',') if x.strip())
    return rows,out


def audit(geometry,bom_path,cpl_path,hand_path,extra_path,output,refresh):
    geo=json.loads(geometry.read_text(encoding='utf-8'))
    extra=json.loads(extra_path.read_text(encoding='utf-8')) if extra_path else []
    bom_rows,bom_refs=refs(bom_path,'Designator')
    _,cpl_refs=refs(cpl_path,'Designator')
    _,hand_refs=refs(hand_path,'Designator')
    physical={r for r,v in geo['footprints'].items()
              if not v.get('excluded_from_bom') and not r.startswith(('TP','H','FID'))}
    synthetic={x['designator'] for x in extra}
    expected=(physical-set(hand_refs))|synthetic
    errors=[]
    for label,values in [('BOM',bom_refs),('CPL',cpl_refs),('hand-fit',hand_refs)]:
        duplicates=sorted({r for r in values if values.count(r)>1})
        if duplicates: errors.append(f'{label} duplicate references: {duplicates}')
    if set(bom_refs)!=expected: errors.append(f'BOM coverage mismatch: expected={sorted(expected)}, actual={sorted(set(bom_refs))}')
    if set(cpl_refs)!=expected: errors.append(f'CPL coverage mismatch: expected={sorted(expected)}, actual={sorted(set(cpl_refs))}')
    if set(hand_refs)!=(physical-expected): errors.append('Hand-fit coverage mismatch')
    stock=[]
    if refresh:
        from jlc_search import search
        for code in sorted({row['LCSC Part #'] for row in bom_rows}):
            matches=[r for r in search(code,30) if r['lcsc']==code]
            if not matches:
                errors.append(f'{code}: no exact live catalog result')
                stock.append({'lcsc':code,'status':'NOT_FOUND'})
            else:
                stock.append(matches[0])
                if not (matches[0]['stock'] or 0): errors.append(f'{code}: assembly stock is zero')
    report={'status':'PASS' if not errors else 'FAIL',
            'generated_utc':datetime.now(timezone.utc).isoformat(),'errors':errors,
            'physical_refs':len(physical),'assembly_refs':len(expected),
            'hand_fit_refs':sorted(hand_refs),'synthetic_refs':sorted(synthetic),
            'live_stock':stock}
    output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))
    if errors: raise SystemExit(1)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('geometry',type=Path)
    ap.add_argument('bom',type=Path)
    ap.add_argument('cpl',type=Path)
    ap.add_argument('hand_fit',type=Path)
    ap.add_argument('output',type=Path)
    ap.add_argument('--extra-assembly',type=Path)
    ap.add_argument('--refresh',action='store_true')
    a=ap.parse_args()
    audit(a.geometry,a.bom,a.cpl,a.hand_fit,a.extra_assembly,a.output,a.refresh)
