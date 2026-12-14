"""Import user-authorized Aside public survey artifacts without daemon auth.
Preserve changed source bytes by hash; normalize observations for model use.
Never execute code supplied by the survey agent.
"""
import csv,json,hashlib,re
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data/processed';DEST=ROOT/'data/raw/aside/overnight'
SOURCE=Path('/Users/ss020/.aside/u/0/sessions/2026-10-28_Q2qoOsQUYzyMpZgS/artifacts/jochiwon-overnight')
assert SOURCE.is_dir(),'Use checkpoint ZIP if the observed public-artifact directory is unavailable'
objects=DEST/'objects';objects.mkdir(exist_ok=True)
manifest=[];new=0
for p in sorted(SOURCE.rglob('*')):
 if not p.is_file() or p.suffix.lower() not in ('.png','.jpg','.jpeg','.webp','.csv','.json','.jsonl','.geojson','.md'):continue
 if 'node_modules' in p.parts:continue
 raw=p.read_bytes();digest=hashlib.sha256(raw).hexdigest();target=objects/(digest+p.suffix.lower())
 if not target.exists():target.write_bytes(raw);new+=1
 manifest.append(dict(source_relative=str(p.relative_to(SOURCE)),sha256=digest,bytes=len(raw),local_file=str(target.relative_to(ROOT))))
lookup={m['source_relative']:m for m in manifest};image_refs={}
hold_source=lookup.get('MAPPING_HOLDS.json')
hold_rules=json.loads((ROOT/hold_source['local_file']).read_text()).get('holds',[]) if hold_source else []
active_holds=[h for h in hold_rules if h.get('active') is True]
alias_source=lookup.get('FIXTURE_EXISTING_SUPPORT_ALIAS_INDEX.jsonl');support_aliases={}
if alias_source:
 for line in (ROOT/alias_source['local_file']).read_text().splitlines():
  if not line.strip():continue
  alias=json.loads(line)
  if alias.get('identity_decision')=='same_support_alias_confirmed' and alias.get('model_placeable_as_existing_manual_candidate'):
   for ident in alias['member_observation_ids']:support_aliases[ident]=dict(anchor_id=alias['source_anchor_observation_id'],source_file=alias_source['local_file'],review=alias)
for m in manifest:
 if m['source_relative'].endswith(('.png','.jpg','.jpeg','.webp')):image_refs.setdefault(Path(m['source_relative']).name,[]).append(m)

def image_reference(row):
 value=next((row.get(k) for k in ('image_file','screenshot','photo','캡처','image','front_image','facade_photo','facade_image') if row.get(k)),None)
 if not value and isinstance(row.get('images'),dict):
  facade=row['images'].get('facade');value=facade.get('file') if isinstance(facade,dict) else facade
 if not value and isinstance(row.get('image_files'),list) and row['image_files']:value=row['image_files'][0]
 return value

def image_for(row,relative):
 value=image_reference(row)
 if not isinstance(value,str):return None
 if '/jochiwon-overnight/' in value:value=value.split('/jochiwon-overnight/',1)[1]
 for candidate in (value,str(Path(relative).parent/value)):
  if candidate in lookup:return lookup[candidate]['local_file']
 candidates=image_refs.get(Path(value).name,[])
 if len(candidates)==1:return candidates[0]['local_file']
 return None

def base(row,relative):
 out=dict(row);out['source_file']=relative;out['local_image']=image_for(row,relative)
 value=image_reference(row)
 converted={'wonmaru-03.png','wonmaru-03-rotate.png','wonmaru-04.png','wonmaru-05.png','wonmaru-06.png',*[f'naechang1-{i:02}.png' for i in (7,8,9,10,15,17,20)]}
 lost={f'naechang1-{i:02}.png' for i in (11,12,13,14,16,18,19,21,22)}
 basename=Path(value).name if isinstance(value,str) else ''
 if basename in converted:out['image_integrity_status']='format-converted screenshot; original capture bytes unavailable; see quality_warning.md'
 elif basename in lost:out['image_integrity_status']='original reported lost by Aside; do not claim original recovered without independent byte evidence'
 else:out['image_integrity_status']='available imported bytes preserved by hash; screenshot authenticity relies on recorded provenance'
 out['pano_url']=next((row.get(k) for k in ('pano_url','url','URL') if row.get(k)),None)
 out['imagery_month']=next((row.get(k) for k in ('imagery_month','capture_month','촬영월') if row.get(k)),None)
 if out['pano_url']:
  match=re.search(r'[?&]p=([^,&]+)',out['pano_url']);out['pano_id']=match.group(1) if match else None
 return out

def apply_source_holds(row,family):
 keys={row.get('id'),row.get('physical_support_id')}-{None,''};rel=row['source_file'].lower()
 matches=[h for h in active_holds if keys.intersection(h.get('keys',[])) or any(p.lower() in rel for p in h.get('source_patterns',[]))]
 if not matches:return row
 fields=('lon','lat','position_basis') if family=='fixture' else ('official_building_id','front_direction_deg','front_normal_deg','frontage_direction_deg')
 prior=dict(row.get('pre_hold',{}));prior.update({k:row[k] for k in fields if row.get(k) is not None});row['pre_hold']=prior
 row['mapping_hold']=dict(active=True,rules=matches,source_file=hold_source['local_file'])
 if family=='facade' and row.get('official_building_id'):row.setdefault('official_building_id_candidate',row['official_building_id'])
 for k in fields:row[k]=None
 if family=='fixture':row['position_basis']='withheld_by_active_source_hold'
 row['placement_status']='withheld_by_active_source_hold'
 return row
def observation_match(path):
 match=re.fullmatch(r'(fixture_observations|facade_observations|mapping_ready)(?:\.v(\d+))?\.(csv|jsonl)',path.name)
 if match:return match[1],int(match[2] or 0),match[3],1
 # Some survey workers retain timestamped fixture CSV names on handoff.
 if 'identified' in path.parts and re.fullmatch(r'[\w-]+_fixture_\d+\.csv',path.name):return 'fixture_observations',0,'csv',0
 return None

fixtures={};facades={};errors=[];ranks={};latest_versions={};superseded=set();mapping_records={}
for m in manifest:
 rel=Path(m['source_relative'])
 match=observation_match(rel)
 if match:
  kind,version,fmt,canonical=match;key=(str(rel.parent),kind);score=version*10+canonical
  if score>=latest_versions.get(key,(-1,None))[0]:latest_versions[key]=(score,m['source_relative'])
for (parent,kind),(version,rel) in latest_versions.items():
 if kind=='mapping_ready':
  for line in (ROOT/lookup[rel]['local_file']).read_text().splitlines():
   if not line.strip():continue
   try:row=json.loads(line)
   except json.JSONDecodeError:continue
   if row.get('id'):mapping_records[row['id']]=row
   for prior in row.get('prior_candidates',[]):
    if prior.get('status') in ('tentative_superseded','tentative_not_selected'):superseded.add(prior['id'])
for m in manifest:
 rel=m['source_relative'];path=ROOT/m['local_file']
 if 'snapshot' in rel.lower() or '/raw/' in rel.lower() or 'preserv' in rel.lower():continue
 match=observation_match(Path(rel))
 if not match or match[0]=='mapping_ready':continue
 family,version,fmt,canonical=match;group=(str(Path(rel).parent),family)
 if latest_versions[group][1]!=rel:continue
 rank=(1000 if 'identified' in Path(rel).parts else 0)+version*10+len(Path(rel).parts)
 if family=='fixture_observations':
  try:
   raw=path.read_bytes()
   try:text=raw.decode('utf-8-sig')
   except UnicodeDecodeError:text=raw.decode('cp949')
   rows=[json.loads(line) for line in text.splitlines() if line.strip()] if fmt=='jsonl' else list(csv.DictReader(text.splitlines()))
   for row in rows:
    out=base(row,rel);out['lon']=row.get('lon') or row.get('longitude') or row.get('경도');out['lat']=row.get('lat') or row.get('latitude') or row.get('위도')
    metadata=mapping_records.get(row.get('id'),{})
    for field in ('duplicate_of','related_id','status'):
     if field in metadata:out[field]=metadata[field]
    out['kind']=row.get('kind') or ''
    out['position_basis']=row.get('position_basis') or ''
    if row.get('id') in support_aliases:out['support_alias']=support_aliases[row['id']]
    key=out.get('id') or hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    if key in superseded:continue
    if key not in fixtures or rank>ranks.get(('fixture',key),-1):fixtures[key]=apply_source_holds(out,'fixture');ranks[('fixture',key)]=rank
  except Exception as e:errors.append(dict(file=rel,error=str(e)))
 if family=='facade_observations':
  try:
   for line in path.read_text(encoding='utf-8-sig').splitlines():
    if not line.strip():continue
    row=json.loads(line);out=base(row,rel);key=row.get('id') or hashlib.sha256(line.encode()).hexdigest()
    if key not in facades or rank>ranks.get(('facade',key),-1):facades[key]=apply_source_holds(out,'facade');ranks[('facade',key)]=rank
  except Exception as e:errors.append(dict(file=rel,error=str(e)))
summary=dict(import_time=datetime.now(timezone.utc).isoformat(),source=str(SOURCE),files=len(manifest),new_content_objects=new,
 image_files=sum(m['source_relative'].endswith(('.png','.jpg','.jpeg','.webp')) for m in manifest),
 facade_records=len(facades),fixture_records=len(fixtures),facades_with_local_image=sum(bool(r['local_image']) for r in facades.values()),
 fixtures_with_local_image=sum(bool(r['local_image']) for r in fixtures.values()),
 positioned_fixture_rows=sum(bool(r['lon'] and r['lat'] and r['position_basis']) for r in fixtures.values()),active_source_hold_rules=len(active_holds),withheld_fixture_records=sum(bool(r.get('mapping_hold')) for r in fixtures.values()),withheld_facade_records=sum(bool(r.get('mapping_hold')) for r in facades.values()),parse_errors=errors)
(DEST/'source_manifest.json').write_text(json.dumps(dict(summary=summary,files=manifest),ensure_ascii=False,indent=2))
(OUT/'streetview_observations.json').write_text(json.dumps(dict(summary=summary,facades=list(facades.values()),fixtures=list(fixtures.values())),ensure_ascii=False,indent=2))
print(json.dumps(summary,ensure_ascii=False,indent=2))
