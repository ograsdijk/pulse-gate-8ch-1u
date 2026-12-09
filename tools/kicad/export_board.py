"""Export a finished KiCad PCB's geometry and JLC assembly files using pcbnew.

Run with KiCad's bundled Python. Positions use the board's auxiliary origin and
Cartesian Y (the same sign convention as kicad-cli export pos). JLC's component
orientation preview remains necessary for asymmetric connectors.
"""
import argparse, csv, json, hashlib, math
from collections import defaultdict
from pathlib import Path
import pcbnew as p

def field_text(fp,key):
    try:
        return fp.GetFieldText(key)
    except KeyError:
        return ''

def natural_key(value):
    import re
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)',value)]

def export(path, out, geometry, hand_refs, extra_assembly=None, group_bom=False):
    b=p.LoadBoard(str(path))
    origin=b.GetDesignSettings().GetAuxOrigin()
    outline=p.SHAPE_POLY_SET()
    if not b.GetBoardPolygonOutlines(outline,False): raise ValueError('Invalid board outline')
    bbox=outline.BBox()  # Edge centerline, excluding the drafting stroke width.
    refs={f.GetReference():f for f in b.GetFootprints()}
    result={'pcb_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'board':{'x':p.ToMM(bbox.GetX()),'y':p.ToMM(bbox.GetY()),
                 'width':p.ToMM(bbox.GetWidth()),'height':p.ToMM(bbox.GetHeight())},
        'footprints':{}}
    bom, cpl, hand=[],[],[]
    for ref,fp in sorted(refs.items()):
        x,y=p.ToMM(fp.GetPosition().x),p.ToMM(fp.GetPosition().y)
        result['footprints'][ref]={'x':x,'y':y,'rotation':fp.GetOrientationDegrees(),
            'value':fp.GetValue(),'footprint':str(fp.GetFPID().GetLibItemName()),
            'excluded_from_bom':fp.IsExcludedFromBOM(),
            'excluded_from_position':fp.IsExcludedFromPosFiles(),
            'fields':{key:field_text(fp,key) for key in
                      ('Manufacturer','MPN','LCSC','JLC Rotation','JLC Offset')},
            'pads':{pad.GetNumber():pad.GetNetname() for pad in fp.Pads() if pad.GetNumber()}}
        if fp.IsExcludedFromBOM() or ref.startswith(('TP','H','FID')): continue
        row=[str(fp.GetValue()),str(ref),str(fp.GetFPID().GetLibItemName()),str(field_text(fp,'LCSC'))]
        if ref in hand_refs:
            hand.append([ref,field_text(fp,'Manufacturer'),field_text(fp,'MPN'),row[3],1])
        else:
            if not row[3].startswith('C'): raise ValueError(f'{ref}: missing LCSC')
            bom.append(row)
            rotation=field_text(fp,'JLC Rotation')
            rotation=float(rotation) if rotation else fp.GetOrientationDegrees()
            # Optional 'JLC Offset' = "dx,dy": footprint-local mm from the KiCad origin
            # to the JLC/EasyEDA package origin (e.g. pin 1 vs. body centre).
            dx,dy=(float(v) for v in field_text(fp,'JLC Offset').split(',')) if field_text(fp,'JLC Offset') else (0.0,0.0)
            a=math.radians(fp.GetOrientationDegrees())
            ox=dx*math.cos(a)+dy*math.sin(a); oy=-dx*math.sin(a)+dy*math.cos(a)
            cpl.append([ref,round(p.ToMM(fp.GetPosition().x-origin.x)+ox,4),
                round(-(p.ToMM(fp.GetPosition().y-origin.y)+oy),4), 'Bottom' if fp.IsFlipped() else 'Top',
                rotation])
    for item in extra_assembly or []:
        required={'designator','comment','footprint','lcsc','x_mm','y_mm','layer','rotation'}
        missing=required-set(item)
        if missing: raise ValueError(f'Extra assembly item missing {sorted(missing)}')
        if not str(item['lcsc']).startswith('C'):
            raise ValueError(f"{item['designator']}: invalid LCSC")
        bom.append([item['comment'],item['designator'],item['footprint'],item['lcsc']])
        cpl.append([item['designator'],item['x_mm'],item['y_mm'],item['layer'],item['rotation']])
    if group_bom:
        grouped=defaultdict(list)
        for comment,ref,footprint,lcsc in bom:
            grouped[(comment,footprint,lcsc)].append(ref)
        bom=[[comment,','.join(sorted(refs,key=natural_key)),footprint,lcsc]
             for (comment,footprint,lcsc),refs in grouped.items()]
    out.mkdir(parents=True,exist_ok=True); geometry.parent.mkdir(parents=True,exist_ok=True)
    for filename,headers,rows in [
        ('BOM_jlcpcb.csv',['Comment','Designator','Footprint','LCSC Part #'],bom),
        ('CPL_jlcpcb.csv',['Designator','Mid X','Mid Y','Layer','Rotation'],cpl),
        ('hand_fit.csv',['Designator','Manufacturer','MPN','LCSC','Quantity'],hand)]:
        with (out/filename).open('w',newline='',encoding='utf-8-sig') as stream:
            writer=csv.writer(stream); writer.writerow(headers); writer.writerows(rows)
    geometry.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(f'Exported {len(cpl)} JLC placements in {len(bom)} BOM rows and {len(hand)} hand-fit components.')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('pcb',type=Path); ap.add_argument('out',type=Path)
    ap.add_argument('geometry',type=Path); ap.add_argument('--hand-fit',default='')
    ap.add_argument('--extra-assembly',type=Path)
    ap.add_argument('--group-bom',action='store_true')
    a=ap.parse_args()
    extra=json.loads(a.extra_assembly.read_text(encoding='utf-8')) if a.extra_assembly else []
    export(a.pcb,a.out,a.geometry,set(filter(None,a.hand_fit.split(','))),extra,a.group_bom)
