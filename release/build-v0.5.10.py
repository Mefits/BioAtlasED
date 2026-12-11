"""Reproduce the Windows v0.5.10 ZIP from the verified public v0.5.9 release."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

BASE='0ad02bdcb8f5df82810c63df6b66bac54e3f215f49c4bdac42621f2ea6e33cfc'
ROOT='BioAtlasED/'
M=ROOT+'Служебное/FILES.sha256.json'
B=ROOT+'Служебное/BUILD.json'
VERSION='0.5.10'
APP=('app/bioatlas/__init__.py','app/bioatlas/travel.py','app/full_controller.py','app/qml/Preparation.qml')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def build(base,output):
    if sha(base.read_bytes()) != BASE:
        raise ValueError('Unexpected public v0.5.9 Windows ZIP')
    with zipfile.ZipFile(base) as archive:
        files={i.filename:archive.read(i) for i in archive.infolist() if not i.is_dir()}
    for name,value in json.loads(files[M]).items():
        if sha(files[ROOT+name])!=value:
            raise ValueError(f'Baseline member mismatch: {name}')
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        for name in APP:
            p=tmp/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(files[ROOT+name])
        patch=Path(__file__).with_name('bioatlas-v0.5.10.patch')
        subprocess.run(['patch','--batch','--forward','--fuzz=0','-p1','-i',str(patch.resolve())],
                       cwd=tmp,check=True)
        for name in APP:files[ROOT+name]=(tmp/name).read_bytes()
    for name in ('README.txt','licenses/NOTICE.txt'):
        files[ROOT+name]=files[ROOT+name].replace(b'0.5.9',VERSION.encode())
    files[ROOT+'RELEASE_NOTES.txt']=(
        'BioAtlasED 0.5.10\n\n'
        'Neutron routes now use each jump supplied by Spansh for the table, HUD and CSV. '
        'The compact view groups jumps into legs without changing the route. '
        'Removed the unsupported efficiency field. Recalculate a saved neutron route to see every jump.\n\n'
    ).encode()+files[ROOT+'RELEASE_NOTES.txt']
    info=json.loads(files[B])
    info.update(version=VERSION,distributionBase='BioAtlasED v0.5.9 Windows x64',
                distributionBaseSHA256=BASE,neutronRouteDetail='every_jump')
    files[B]=(json.dumps(info,ensure_ascii=False,indent=2)+'\n').encode()
    files[M]=(json.dumps({n[len(ROOT):]:sha(b) for n,b in sorted(files.items()) if n!=M},
        ensure_ascii=False,indent=2)+'\n').encode()
    with zipfile.ZipFile(output,'w') as archive:
        for name,data in sorted(files.items()):
            item=zipfile.ZipInfo(name,date_time=(2026,12,11,0,0,0))
            item.create_system=0
            archive.writestr(item,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=5)
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        for n,h in json.loads(archive.read(M)).items():assert sha(archive.read(ROOT+n))==h,n
    print(output.name,output.stat().st_size,sha(output.read_bytes()))

if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
