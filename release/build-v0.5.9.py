"""Reproducible BioAtlasED ×6 candidate from the verified v0.5.8 Windows ZIP."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

BASES = {
    '5895fde6224298b7442385f1c72136a537b7bc4acac714e1ae147e3e1395fb9c',
    'e7f9b9d50dc56d1134d63c2c263fd6c44465b6c30f8b8da4f75e4402393cd9ed',
}
ROOT = 'BioAtlasED/'
M = ROOT+'\u0421\u043b\u0443\u0436\u0435\u0431\u043d\u043e\u0435/FILES.sha256.json'
B = M.replace('FILES.sha256.json','BUILD.json')
VERSION = '0.5.9'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def build(base, output):
    digest=sha(base.read_bytes())
    if digest not in BASES:
        raise ValueError(f'Unexpected v0.5.8 ZIP: {digest}')
    with zipfile.ZipFile(base) as archive:
        files={i.filename:archive.read(i) for i in archive.infolist() if not i.is_dir()}
    for name,value in json.loads(files[M]).items():
        if sha(files[ROOT+name])!=value:
            raise ValueError(f'Manifest mismatch: {name}')
    travel=ROOT+'app/bioatlas/travel.py'
    source=files[travel].decode()
    start=source.index('        if boost==6:\n')
    end=source.index("        jump_range=number(settings['range']",start)
    assert source.count('        if boost==6:\n')==1
    source=source[:start]+source[end:]
    old=("# Spansh /api/route accepts only the standard neutron plotter parameters.\n"
         "        # Calculate waypoints as separate jobs, not unsupported `via` payloads.")
    new=("# Preserve the unboosted jump range; Spansh applies the multiplier only to neutron jumps.\n"
         "        # Keep individual jobs for the existing intermediate waypoint behavior.")
    assert source.count(old)==1
    source=source.replace(old,new)
    old="            result=get_route('route',{'from':current,'to':target,'range':jump_range,'efficiency':efficiency},cancel,emit)"
    new=("            params={'from':current,'to':target,'range':jump_range,\n"
         "                    'efficiency':efficiency,'supercharge_multiplier':int(boost)}\n"
         "            result=get_route('route',params,cancel,emit)")
    assert source.count(old)==1
    files[travel]=source.replace(old,new).encode()
    for name in ('app/bioatlas/__init__.py','README.txt','licenses/NOTICE.txt'):
        files[ROOT+name]=files[ROOT+name].replace(b'0.5.8',VERSION.encode())
    files[ROOT+'RELEASE_NOTES.txt']=(
        'BioAtlasED 0.5.9\n\n'
        'Fixed Caspian neutron routing: the selection is sent to Spansh as '
        'supercharge_multiplier=4 or 6. The ordinary jump range is unchanged.\n'
    ).encode() + b'\n' + files[ROOT+'RELEASE_NOTES.txt']
    info=json.loads(files[B])
    info.update(version=VERSION, distributionBase='BioAtlasED v0.5.8 Windows x64',
                distributionBaseSHA256=digest, neutronMultipliers=[4,6])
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
        for n,h in json.loads(archive.read(M)).items():
            assert sha(archive.read(ROOT+n))==h,n
    print(output.name,output.stat().st_size,sha(output.read_bytes()))

if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
