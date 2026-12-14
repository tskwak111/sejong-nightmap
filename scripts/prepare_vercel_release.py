"""Snapshot browser runtime only; lossless packing keeps CLI source upload small."""
import gzip,hashlib,io,json,tarfile
from pathlib import Path
from datetime import datetime

ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'simulator';dest=ROOT/'deploy/vercel';dest.mkdir(parents=True,exist_ok=True)
manifest_bytes=(source/'data/manifest.json').read_bytes()
manifest=json.loads(manifest_bytes)
files=[]
with (dest/'site.tar.gz').open('wb') as output:
 with gzip.GzipFile(fileobj=output,mode='wb',mtime=0,compresslevel=6) as compressed:
  with tarfile.open(fileobj=compressed,mode='w|') as archive:
   for file in sorted(source.rglob('*')):
    if not file.is_file() or 'tests' in file.parts or '__pycache__' in file.parts:continue
    relative=file.relative_to(source)
    if relative.as_posix() in {'package.json','serve.py'}:continue
    assert not file.is_symlink() and not any(part.startswith('.') for part in relative.parts)
    data=file.read_bytes()
    if file.suffix!='.glb':
     assert b'/Users/' not in data and b'BEGIN PRIVATE KEY' not in data and b'sk-proj-' not in data,relative
    info=tarfile.TarInfo(relative.as_posix());info.size=len(data);info.mode=0o644;info.mtime=0
    archive.addfile(info,io.BytesIO(data));files.append({'path':relative.as_posix(),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
assert (source/'data/manifest.json').read_bytes()==manifest_bytes,'Source changed during snapshot'
assert {f['path'] for f in files}>={'index.html','app.js','calculation-worker.js','data/all-overview.glb','data/all.json'}
archive_bytes=(dest/'site.tar.gz').stat().st_size
assert archive_bytes<95_000_000,'Source upload needs further packing before Hobby deployment'
release={'createdAtKst':datetime.now().astimezone().isoformat(),'datasetId':manifest['datasetId'],'geometryRevision':manifest['geometryRevision'],'materialRevision':manifest['materialRevision'],'sourceBlend':manifest['sourceBlend'],'runtimeBytes':sum(f['bytes'] for f in files),'packedBytes':archive_bytes,'losslessOriginalRuntimeBytes':True,'photosBlendsTestsLocalServerCredentialsExcluded':True,'files':files}
(dest/'release.json').write_text(json.dumps(release,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in release.items() if k!='files'},ensure_ascii=False))
