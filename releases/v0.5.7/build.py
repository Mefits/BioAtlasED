"""Reproduce the v0.5.7 Windows distribution from a hash-pinned public asset."""
import argparse, hashlib, json, zipfile
from pathlib import Path, PurePosixPath

BASE_SHA = 'bb95fbf91a54dd0aa2c5ed820bbeb7c9656a0f9ad54dfb89bc58aa661dbd9c7d'
VERSION = '0.5.7'
ROOT = 'BioAtlasED/'
HERE = Path(__file__).resolve().parent

def sha(data):
    return hashlib.sha256(data).hexdigest()

def build(base, out):
    if sha(base.read_bytes()) != BASE_SHA:
        raise SystemExit('Incorrect base ZIP SHA-256; expected the official BioAtlasED v0.5.6 Windows x64 asset.')
    with zipfile.ZipFile(base) as archive:
        files = {i.filename[len(ROOT):]: archive.read(i) for i in archive.infolist() if i.filename.startswith(ROOT) and not i.is_dir()}
    manifest = 'Служебное/FILES.sha256.json'
    build_info = 'Служебное/BUILD.json'
    old_hashes = json.loads(files[manifest])
    for name in old_hashes:
        if sha(files[name]) != old_hashes[name]:
            raise SystemExit(f'Base manifest mismatch: {name}')
    for p in (HERE/'overlay').rglob('*'):
        if p.is_file():
            name='app/'+p.relative_to(HERE/'overlay').as_posix()
            if name not in files: raise SystemExit(f'Unexpected new overlay path: {name}')
            files[name]=p.read_bytes()
    for name in ('README.txt','licenses/NOTICE.txt'):
        files[name]=files[name].replace(b'0.5.6', VERSION.encode(),1)
    files['README.txt'] += ('\n\nНОВОЕ В 0.5.7\nСм. RELEASE_NOTES.txt.\n').encode()
    files['RELEASE_NOTES.txt']=(HERE/'RELEASE_NOTES.md').read_bytes()
    files['licenses/NOTICE.txt'] += b'\nEditorial interface pass adapted from Unslop by Damir Sokolovsky (CC BY 4.0):\nhttps://github.com/heydamir/unslop\n'
    info=json.loads(files[build_info])
    info.update(version=VERSION,uiRevision='editorial-02',distributionBase='BioAtlasED v0.5.6 Windows x64',distributionBaseSHA256=BASE_SHA)
    info.setdefault('uiChanges',[]).append('Atlas upload/refresh states, survey-to-route flow, active stop separated from inspection, route distances and stop progress.')
    files[build_info]=(json.dumps(info,ensure_ascii=False,indent=2)+'\n').encode()
    files[manifest]=(json.dumps({n:sha(b) for n,b in sorted(files.items()) if n!=manifest},ensure_ascii=False,indent=2)+'\n').encode()
    out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,data in sorted(files.items()):
            if PurePosixPath(name).is_absolute() or '..' in PurePosixPath(name).parts:
                raise SystemExit(f'Unexpected archive path: {name}')
            item=zipfile.ZipInfo(ROOT+name,date_time=(2026,12,7,0,0,0))
            item.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(item,data,compresslevel=6)
    with zipfile.ZipFile(out) as archive:
        assert archive.testzip() is None
        for n,digest in json.loads(archive.read(ROOT+manifest)).items():
            assert sha(archive.read(ROOT+n))==digest
    print(sha(out.read_bytes()),out.name)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('base',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    build(a.base,a.output)
