"""Reject incomplete or stale KiCad fabrication packages."""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def board_copper_layers(path):
    text=path.read_text(encoding='utf-8')
    layers=[]
    for number,name in re.findall(r'^\s*\((\d+)\s+"((?:F|B|In\d+)\.Cu)"',text,re.M):
        layers.append((int(number),name))
    return [name for _,name in layers]


def verify(pcb,gerbers,archive,manifest):
    jobs=list(gerbers.glob('*-job.gbrjob'))
    if len(jobs)!=1: raise ValueError(f'Expected one Gerber job file, found {len(jobs)}')
    job=json.loads(jobs[0].read_text(encoding='utf-8-sig'))
    expected=board_copper_layers(pcb)
    attrs=job.get('FilesAttributes',[])
    copper=[a for a in attrs if str(a.get('FileFunction','')).startswith('Copper,')]
    if len(copper)!=len(expected):
        raise ValueError(f'Copper-layer mismatch: PCB={expected}, Gerber job={len(copper)} layers')
    if job.get('GeneralSpecs',{}).get('LayerNumber')!=len(expected):
        raise ValueError('Gerber job LayerNumber does not match the PCB')
    listed={a['Path'] for a in attrs}
    missing=[name for name in listed if not (gerbers/name).is_file()]
    if missing: raise ValueError(f'Gerber job references missing files: {missing}')
    pth=list(gerbers.glob('*-PTH.drl'))
    npth=list(gerbers.glob('*-NPTH.drl'))
    if len(pth)!=1 or len(npth)!=1:
        raise ValueError('Expected exactly one PTH and one NPTH drill file')
    disk={p.name for p in gerbers.iterdir() if p.is_file()}
    with zipfile.ZipFile(archive) as zf:
        zipped={Path(n).name for n in zf.namelist() if not n.endswith('/')}
    if disk!=zipped:
        raise ValueError(f'ZIP/staging mismatch: missing={sorted(disk-zipped)}, extra={sorted(zipped-disk)}')
    report={
        'status':'PASS','pcb':pcb.name,  # file name only: no machine paths in a published manifest
        'pcb_sha256':sha256(pcb),
        'copper_layers':expected,'gerber_job':jobs[0].name,
        'pth_drill':pth[0].name,'npth_drill':npth[0].name,
        'zip':archive.name,'zip_sha256':sha256(archive),
        'files':{p.name:sha256(p) for p in sorted(gerbers.iterdir()) if p.is_file()},
    }
    manifest.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(f"Verified {len(expected)} copper layers, split drills, and {len(disk)} packaged files.")


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('pcb',type=Path)
    ap.add_argument('gerbers',type=Path)
    ap.add_argument('archive',type=Path)
    ap.add_argument('manifest',type=Path)
    a=ap.parse_args()
    verify(a.pcb,a.gerbers,a.archive,a.manifest)
