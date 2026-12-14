"""Publish model/source conflicts for inspection, never invent corrected positions."""
import argparse,base64,hashlib,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--audit',default='output/comprehensive_audit_20261029/geometry-audit.json');p.add_argument('--inventory',default='output/light_inventory_20261029/inventory-audit.json');p.add_argument('--data-dir',default='simulator/data');p.add_argument('--world-scene',default='data/processed/world_scene.json');p.add_argument('--photo-reviews',default='data/processed/public_fixture_photo_review.json');p.add_argument('--building-reviews',default='data/processed/building_source_association_reviews.json');a=p.parse_args()
data_dir=ROOT/a.data_dir
report=json.loads((ROOT/a.audit).read_text());manifest=json.loads((data_dir/'manifest.json').read_text());data=json.loads((data_dir/'all.json').read_text());world=json.loads((ROOT/a.world_scene).read_text())
lights={l['id']:l for l in data['lights'] if not l['virtual']};buildings={b['official_id'] for b in world['buildings']};quality={};n=len(data['points']);bits=base64.b64decode(data['visibility']);indices={l['id']:j for j,l in enumerate(data['lights'])}
zero=[]
for identity,l in lights.items():
 j=indices[identity]
 if not any((bits[(j*n+i)>>3]>>((j*n+i)&7))&1 for i in range(n)):zero.append(identity)
for row in report['heads_inside_buildings']:
 identity=row['id'];assert identity in lights and row['building']['id'] in buildings
 assert math.dist(lights[identity]['position'],row['head_local_xyz_m'])<.001
 assert identity in zero
 quality[identity]={'insideBuilding':True,'buildingId':row['building']['id'],'buildingAddress':row['building']['address'],'insideDepthM':row['inside_depth_m'],'installationType':row['attachment'],'visibleWholeAreaSamples':0,'basis':'Model geometry/visibility inspection; actual installation identity and position unverified.','possibleNearbyRecords':[]}
assert set(zero)==set(quality),'Update geometry audit after source changes'
for pair in report['support_nearby']:
 for own,other in [(pair['a'],pair['b']),(pair['b'],pair['a'])]:
  identity=own+'/modeled-head-1';other_id=other+'/modeled-head-1'
  if identity not in lights or other_id not in lights:continue
  q=quality.setdefault(identity,{'insideBuilding':False,'possibleNearbyRecords':[]})
  q['possibleNearbyRecords'].append({'id':other_id,'distanceM':pair['distance_m'],'identityConfirmed':False})
grouped=0
for support in world['fixtures']:
 identity=support['id']+'/modeled-head-1';records=support.get('source_records',[])
 if not support['id'].startswith('public-security-') or identity not in lights or len(records)<2:continue
 grouped+=1;q=quality.setdefault(identity,{'insideBuilding':False,'possibleNearbyRecords':[]})
 q['coLocatedSourceRows']=len(records)
 q['sourceFacilityLabels']=[r.get('보안등위치명','') for r in records]
 q['physicalSupportIdentityConfirmed']=False
summary={'registeredEmitters':len(lights),'headsInsideModeledBuildings':len(zero),'poleHeadsInside':sum(q.get('installationType') in ('한전주','전용주') for q in quality.values()),'buildingMountedInside':sum(q.get('installationType')=='건축물' for q in quality.values()),'nearbySupportPairs':len(report['support_nearby']),'intersectingBuildingPairs':len(report['building_collisions']),'crossingRoadCenterlines':len(report['road_centerlines_inside_buildings']),'confirmedDuplicateFacilities':0,'originalCoordinatesMoved':0}
summary['coLocatedSourceGroups']=grouped
inventory=json.loads((ROOT/a.inventory).read_text())
assert inventory['checksPassed'] and inventory['datasetId']==manifest['datasetId'] and inventory['geometryRevision']==manifest['geometryRevision'],'Repeat source inventory reconciliation after source/layout changes'
for raw in inventory['rawSources'].values():
 assert hashlib.sha256((ROOT/raw['path']).read_bytes()).hexdigest()==raw['sha256'],'Inventory source bytes changed'
assert inventory['summary']['modeledExistingEmitters']==len(lights)
assert inventory['summary']['publicSourceRows']==sum(f.get('source_row_count',0) for f in world['fixtures'] if f['id'].startswith('public-security-'))
for row in inventory['emitterInventory']:
 identity=row['id'];assert identity in lights
 assert math.dist([row['head_x_m'],row['head_y_m'],row['head_z_m']],lights[identity]['position'])<.000001
 q=quality.setdefault(identity,{'insideBuilding':False,'possibleNearbyRecords':[]})
 q['sourceKind']=row['kind'];q['representedPublicRows']=row['represented_public_rows']
 if row['source_longitude'] is not None:q['sourceAnchorLonLat']=[row['source_longitude'],row['source_latitude']]
 fixture=next((f for f in world['fixtures'] if f['id']==row['support_id']),{})
 if fixture.get('photo_geometry_fit'):
  fit=fixture['photo_geometry_fit'];q['photoObservedHeadCount']=fit['photo_observed_head_count'];q['photoDate']=fit['imagery_date'];q['heightCrossViewRangesM']=fit['height_cross_view_ranges_m'];q['absoluteAccuracyVerified']=False;q['candidateBaseLonLat']=[row['modeled_support_longitude'],row['modeled_support_latitude']]
  if fit.get('height_estimation_note'):q['heightEstimationNote']=fit['height_estimation_note']
  if fit.get('possible_source_associations'):q['possiblePhotoSourceAssociations']=fit['possible_source_associations']
 if fixture.get('photo_style_fit'):
  fit=fixture['photo_style_fit'];q['photoStyleReview']={'note':fit['note'],'photos':fit['photos'],'numericPoseAdmitted':False,'heightFieldVerified':False,'sourceReceipt':fit['source_receipt']}
review_path=ROOT/a.photo_reviews
if review_path.exists():
 review_document=json.loads(review_path.read_text());reviews=review_document['reviews']
 assert len({r['supportId'] for r in reviews})==len(reviews),'Duplicate source photo review'
 for review in reviews:
  identity=review['supportId']+'/modeled-head-1';q=quality[identity]
  assert review['physicalIdentityConfirmed'] is False and review['facilityCoordinates'] is None and review['measuredHeightM'] is None
  assert math.dist(q['sourceAnchorLonLat'],review['sourceCoordinate'])<.00000001
  if review.get('sourceReceipt'):
   receipt=json.loads((ROOT/review['sourceReceipt']).read_text())
   if 'files' in receipt:hashes={r['path']:r['sha256'] for r in receipt['files']}
   else:hashes={str(Path(review['observationRecord']).parent/Path(name)):digest for name,digest in receipt['sourceChecksums'].items()}
   record=review['observationRecord'];assert hashlib.sha256((ROOT/record).read_bytes()).hexdigest()==hashes[record],'Source photo finding changed'
   document=json.loads((ROOT/record).read_text())
   if document.get('schema')=='batch01-findings-v1':
    raw_case=next(c for c in document['cases'] if c['id']==review['observationCaseSupportId'])
    assert raw_case['id']==review['supportId'] and raw_case['facility_position'] is None and raw_case['height_m'] is None
    assert math.dist(raw_case['official_source_coordinate'],review['sourceCoordinate'])<1e-8
    fixture=next(f for f in world['fixtures'] if f['id']==review['supportId'])
    attrs={k.lstrip('\ufeff'):v for k,v in raw_case['official_security_source_record']['properties'].items()}
    assert all(attrs[k]==v for k,v in fixture['source_records'][0].items())
    per_case_path=str(Path(record).parent/raw_case['per_case_record'])
    assert hashlib.sha256((ROOT/per_case_path).read_bytes()).hexdigest()==hashes[per_case_path]
    per_case=json.loads((ROOT/per_case_path).read_text())
    assert per_case['id']==review['supportId'] and per_case['facility_position'] is None and per_case['height_m'] is None and per_case['public_id_match']=='unknown'
    assert per_case['photos']==raw_case['case_observation']['photos']
    comparison_path=review['sourceComparison']
    assert hashlib.sha256((ROOT/comparison_path).read_bytes()).hexdigest()==hashes[comparison_path]
    comparison=next(c for c in json.loads((ROOT/comparison_path).read_text())['cases'] if c['supportId']==review['supportId'])
    assert comparison['sourceFixture']==fixture and comparison['noPoseHeightOrGeometryAdmitted'] is True
    building=next(b for b in world['buildings'] if b['official_id']==comparison['sourceBuilding']['official_id'])
    assert comparison['sourceBuilding']==building and all(r['rawToWorldAreaDifferenceM2']<1e-6 for r in comparison['sourceRecords'])
    captures={c['file']:{**c,'provider':'NAVER','displayed_month':c['imagery_month']} for c in raw_case['photo_evidence'] if c.get('pano_id') and c.get('imagery_month')}
    assert len({c['pano_id'] for c in captures.values()})>=2
    case={'supportId':raw_case['id'],'source_location_name':attrs['보안등위치명'],'candidate_public_id_verified':False,'light_height':None,'field_coordinates':None,'key_images':list(captures),'capture_records':captures}
   elif document.get('schema')=='batch14-findings-v1':
    assert document['support_id']==review['observationCaseSupportId']==review['supportId'] and document['case_status'].startswith('HOLD_')
    assert document['model_head_lonlat'] is None and document['observed_poles'][0]['public_id_match']=='HOLD'
    assert math.dist(document['source_public_lonlat'],review['sourceCoordinate'])<.00000001
    case={'supportId':document['support_id'],'source_location_name':document['public_management_location'],'candidate_public_id_verified':False,'light_height':None,'field_coordinates':None,
          'key_images':[p for candidate in document['observed_poles'] for p in candidate['evidence']]}
   elif document.get('schema')=='batch18-findings-v1':
    assert document['supportId']==review['observationCaseSupportId']==review['supportId'] and document['status'].startswith('HOLD_')
    assert document['confirmed_public_id_physical_count']==0 and document['plate']['full_source_label_exact_match'] is False
    assert math.dist(document['source_coordinate'],review['sourceCoordinate'])<.00000001
    metadata_path=Path(record).parent/'capture-metadata.json'
    assert hashlib.sha256((ROOT/metadata_path).read_bytes()).hexdigest()==hashes[str(metadata_path)],'Source capture metadata changed'
    metadata=json.loads((ROOT/metadata_path).read_text());assert metadata['supportId']==review['supportId']
    case={'supportId':document['supportId'],'source_location_name':document['source_location'],'candidate_public_id_verified':False,'light_height':None,'field_coordinates':None,
          'key_images':[p['file'] for p in metadata['images'] if p['kind'] in ('street','street_detail') and p.get('displayed_month')]}
   elif document.get('schema') in ('batch21-findings-v1','batch23-findings-v1','batch25-findings-v1','batch26-findings-v1','batch27-findings-v1'):
    assert document['counts']['confirmed_physical_public_ids']==0
    raw_case=next(c for c in document['cases'] if c['id']==review['observationCaseSupportId'])
    assert raw_case['id']==review['supportId'] and raw_case['verified_facility_coordinate'] is None and raw_case['holds']
    if document['schema'] in ('batch26-findings-v1','batch27-findings-v1'):
     assert raw_case['verified_pole_height_m'] is None and raw_case['verified_lamp_head_center_height_m'] is None
    else:
     assert raw_case['verified_facility_height_m'] is None
    assert raw_case.get('verified_lamp_head_height_m') is None and raw_case.get('verified_lamp_head_center_height_m') is None and raw_case.get('verified_pole_height_m') is None and raw_case.get('verified_facility_height_m') is None
    assert math.dist(raw_case['source_point'],review['sourceCoordinate'])<.00000001
    source_fixture=next(f for f in world['fixtures'] if f['id']==review['supportId'])
    assert raw_case['source_installation'] in [r['설치형태'] for r in source_fixture['source_records']]
    source_building=next(b for b in world['buildings'] if b['official_id']==raw_case['building']['official_id'])
    for field in ('height_m','display_height_m','levels','parcel_address'):assert raw_case['building'][field]==source_building[field]
    metadata_path=Path(record).parent/review['supportId']/'capture-metadata.json'
    assert hashlib.sha256((ROOT/metadata_path).read_bytes()).hexdigest()==hashes[str(metadata_path)]
    metadata=json.loads((ROOT/metadata_path).read_text());assert metadata['case']==review['supportId']
    captures={review['supportId']+'/'+c['file']:c for c in metadata['captures'] if c['kind'] in ('street','street_detail') and c.get('displayed_month')}
    case={'supportId':raw_case['id'],'source_location_name':raw_case['source_label'],'candidate_public_id_verified':False,'light_height':None,'field_coordinates':None,'key_images':list(captures),'capture_records':captures}
   elif document.get('schema')=='reality-alignment-batch37-findings-v1':
    attrs=document['source_attributes'];target=json.loads((Path(record).parent/'input.json').read_text())
    input_path=str(Path(record).parent/'input.json')
    assert hashlib.sha256((ROOT/input_path).read_bytes()).hexdigest()==hashes[input_path]
    assert attrs['light_source_id']==review['observationCaseSupportId']==review['supportId']=='public-security-91'
    assert all(v is None for v in document['measurement_results'].values()) and document['holds']['light_identity'].startswith('HOLD:')
    assert math.dist(target['sourceHeadDiagnostic']['support_local_xy_m'],next(f for f in world['fixtures'] if f['id']==review['supportId'])['xy'])<1e-6
    source_fixture=next(f for f in world['fixtures'] if f['id']==review['supportId'])
    assert attrs['source_installation_type'] in [r['설치형태'] for r in source_fixture['source_records']]
    captures={c['file']:c for c in document['captures'] if c['kind']=='street' and c.get('displayed_month')}
    assert len({c['pano_id'] for c in captures.values()})==2
    for capture in captures.values():
     metadata_path=str(Path(record).parent/capture['metadata_file'])
     assert hashlib.sha256((ROOT/metadata_path).read_bytes()).hexdigest()==hashes[metadata_path]
    case={'supportId':attrs['light_source_id'],'source_location_name':attrs['light_source_label'],'candidate_public_id_verified':False,'light_height':None,'field_coordinates':None,'key_images':list(captures),'capture_records':captures}
   elif document.get('schema')=='reality-alignment-batch38-findings-v1':
    attrs=document['source'];target=json.loads((Path(record).parent/'input.json').read_text())
    input_path=str(Path(record).parent/'input.json')
    assert hashlib.sha256((ROOT/input_path).read_bytes()).hexdigest()==hashes[input_path]
    assert attrs['fixture_id']==review['observationCaseSupportId']==review['supportId']=='public-security-318'
    assert all(v is None for v in document['measurements'].values()) and document['model_changes'] is False
    source_fixture=next(f for f in world['fixtures'] if f['id']==review['supportId'])
    assert target['sourceFixture']==source_fixture
    source_building=next(b for b in world['buildings'] if b['official_id']==attrs['building_id'])
    assert target['sourceBuilding']==source_building
    assert attrs['building_height_A16_m']==source_building['height_m']==15.4 and attrs['building_levels']==source_building['levels']==4
    assert attrs['source_installation_type'] in [r['설치형태'] for r in source_fixture['source_records']]
    captures={c['file']:c for c in document['captures'] if c['kind']=='street' and c.get('displayed_month')}
    assert len(captures)==3 and len({c['pano_id'] for c in captures.values()})==2
    for capture in captures.values():
     metadata_path=str(Path(record).parent/capture['metadata_file'])
     assert hashlib.sha256((ROOT/metadata_path).read_bytes()).hexdigest()==hashes[metadata_path]
    case={'supportId':attrs['fixture_id'],'source_location_name':attrs['fixture_label'],'candidate_public_id_verified':False,'light_height':None,'field_coordinates':None,'key_images':list(captures),'capture_records':captures}
   elif document.get('schema')=='root-checked-photo-hold-v1':
    assert document['supportId']==review['observationCaseSupportId']==review['supportId']
    assert document['candidate_public_id_verified'] is False and document['noSourcePoseHeightOrModelAdmitted'] is True
    assert all(v is None for v in document['measurements'].values())
    source_fixture=next(f for f in world['fixtures'] if f['id']==review['supportId'])
    assert document['sourceFixture']==source_fixture
    source_building=next(b for b in world['buildings'] if b['official_id']==document['sourceBuilding']['official_id'])
    assert document['sourceBuilding']==source_building
    for key in ['sourceInputFile','captureLogExcerpts','captureMetadata','registration']:
     path=document[key];assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==hashes[path]
    target=json.loads((ROOT/document['sourceInputFile']).read_text())
    assert target['sourceFixture']==source_fixture and target['sourceBuilding']==source_building
    captures={c['file']:c for c in document['captures']}
    assert len(captures)>=2 and len({c['pano_id'] for c in captures.values()})>=2
    for capture in captures.values():
     path=capture['metadata_file'];assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==hashes[path]
     metadata=json.loads((ROOT/path).read_text());assert metadata['id']==capture['pano_id'] and metadata['info']['photodate'][:7]==capture['displayed_month']
    case={**document,'key_images':list(captures),'capture_records':captures,'key_images_root_relative':True}
   elif document.get('schema')=='batch19-findings-v1':
    assert document['supportId']==review['observationCaseSupportId']==review['supportId'] and document['status'].startswith('HOLD_')
    assert document['confirmed_physical_public_id_count']==0 and math.dist(document['source_coordinate'],review['sourceCoordinate'])<.00000001
    metadata_path=Path(record).parent/'capture-metadata.json';assert hashlib.sha256((ROOT/metadata_path).read_bytes()).hexdigest()==hashes[str(metadata_path)]
    metadata=json.loads((ROOT/metadata_path).read_text());assert metadata['supportId']==review['supportId']
    case={'supportId':document['supportId'],'source_location_name':document['public_location_name'],'candidate_public_id_verified':False,'light_height':None,'field_coordinates':None,
          'key_images':[p['file'] for p in metadata['images'] if p['kind'] in ('street','street_detail') and p.get('displayed_month')]}
   else:
    case=next(r for r in document['cases'] if r['supportId']==review['observationCaseSupportId'])
   assert case['supportId']==review['supportId'] and case['candidate_public_id_verified'] is False and case['light_height'] is None and case['field_coordinates'] is None,'Do not promote unverified case identity/height'
   fixture=next(f for f in world['fixtures'] if f['id']==review['supportId'])
   assert case['source_location_name'] in [r['보안등위치명'] for r in fixture['source_records']],'Case source label mismatch'
   for photo in review['photos']:
    relative=photo['file'] if case.get('key_images_root_relative') else Path(photo['file']).relative_to(Path(record).parent).as_posix()
    assert relative in case['key_images'],'Photograph belongs to a different reviewed case'
    if 'capture_records' in case:
     capture=case['capture_records'][relative];assert photo['url']==capture['url'] and photo['month']==capture['displayed_month'] and photo['provider']==capture['provider']
    assert hashlib.sha256((ROOT/photo['file']).read_bytes()).hexdigest()==hashes[photo['file']],'Source photograph changed'
  q['areaPhotoReview']={'status':review['status'],'physicalIdentityConfirmed':False,'observedSceneHeadLowerBound':review['observedSceneHeadLowerBound'],'description':review['description'],'limits':review.get('limits',''),'photos':[{k:p.get(k,'') for k in ('url','month','provider','viewNote')} for p in review['photos']],'record':review['observationRecord']}
 summary['nearbyPhotoSurveyGroups']=len(reviews)
 summary['photoSurveyPublicIdentityConfirmed']=0
 # A readable label does not validate a coordinate, height or current asset.
 nameplates=review_document.get('nameplates',[]);seen_nameplates=set()
 for review in nameplates:
  support=review['supportId'];assert support not in seen_nameplates;seen_nameplates.add(support)
  fixture=next(f for f in world['fixtures'] if f['id']==support)
  labels=[r['보안등위치명'] for r in fixture['source_records']]
  matched=review['matchedSourceLabel']
  assert labels.count(matched)==1
  assert ''.join(line for line in review['observedLines'] if line!='보안등')==matched
  assert review['physicalIdentityConfirmed'] is False and review['facilityCoordinates'] is None and review['measuredHeightM'] is None
  q=quality[support+'/modeled-head-1'];assert math.dist(q['sourceAnchorLonLat'],review['sourceCoordinate'])<.00000001
  q['nameplateTextReview']={k:review[k] for k in ('observedLines','matchedSourceLabel','photos','observationRecord','physicalIdentityConfirmed','facilityCoordinates','measuredHeightM')}
 summary['sourceNameplateTextMatches']=len(nameplates)
building_reviews=[];building_review_path=ROOT/a.building_reviews
if building_review_path.exists():
 rows=json.loads(building_review_path.read_text())['reviews'];seen=set();by_id={b['official_id']:b for b in world['buildings']}
 for review in rows:
  identity=review['buildingId'];assert identity in by_id and identity not in seen;seen.add(identity);building=by_id[identity]
  assert review['physicalIdentityConfirmed'] is False and review['heightFieldMeasured'] is False
  assert review['sourceHeightM']==building['height_m'] and review['sourceFloors']==building['levels']
  assert hashlib.sha256(json.dumps(building['points'],separators=(',',':')).encode()).hexdigest()==review['sourceGeometrySha256'],'Recheck source association after footprint changes'
  receipt=json.loads((ROOT/review['sourceReceipt']).read_text());record=review['sourceRecord'];is_batch32=review.get('schema')=='batch32-building-association-v1'
  if is_batch32:
   base=Path(record).parent;hashes={str(base/str(Path(name))):digest for name,digest in receipt['sourceChecksums'].items()}
  else:hashes={r['path']:r['sha256'] for r in receipt['files']}
  assert hashlib.sha256((ROOT/record).read_bytes()).hexdigest()==hashes[record]
  document=json.loads((ROOT/record).read_text());case=document
  if is_batch32:
   assert document['schema']=='reality-alignment-batch32-findings-v1' and all(v is None for v in document['measurements'].values())
   case=next(c for c in document['cases'] if c['building_id']==identity);assert case['decision'].startswith('HOLD.')
   targets_path=review['sourceTargets'];assert hashlib.sha256((ROOT/targets_path).read_bytes()).hexdigest()==hashes[targets_path]
   target=next(c for c in json.loads((ROOT/targets_path).read_text())['cases'] if c['buildingId']==identity);assert target['case']==case['case']
   original=target['sourceBuilding'];assert original['points']==building['points'] and original['rings']==building['rings']
   assert review['sourceHeightM'] is not None and review.get('displayAssumedHeightM') is None
   assert original['height_m']==case['source']['source_A16_height_m']==review['sourceHeightM'] and original['levels']==case['source']['levels']==review['sourceFloors']
   assert review['sourceName']==original['name']==building['name'] and review['sourceAddress']==original['parcel_address']==building['parcel_address']
   check=ROOT/review['sourceOriginalCheck'];assert hashlib.sha256(check.read_bytes()).hexdigest()==review['sourceOriginalCheckSha256'];proof=json.loads(check.read_text());row=next(c for c in proof['cases'] if c['id']==identity)
   assert row['rawToWorldPolygonDifferenceM2']<1e-6 and row['rawA16']==review['sourceHeightM'] and row['rawA26']==review['sourceFloors'] and proof['physicalIdentityOrCurrentPresenceMeasured'] is False
   registration=ROOT/review['mapRegistration'];assert hashlib.sha256(registration.read_bytes()).hexdigest()==review['mapRegistrationSha256'];reg=json.loads(registration.read_text());assert reg['metricHeightsAndPhysicalIdsAdopted'] is False
   registered=next(c for c in reg['cases'] if c['sourceBuilding']==identity);assert registered['registrationFitOnlyNotFieldAccuracy'] is True and len(registered['matchedPatches'])>=3
   photo_records={c['file']:c for c in case['captures'] if c['kind']=='street'}
  elif case.get('schema')=='batch20-findings-v1':
   assert case['status'].startswith('HOLD_')
   target=case['target_small'];assert target['id']==identity and target['source_official_height_m'] is review['sourceHeightM'] is None
   assert review['sourceName']==building['name'] and review['sourceAddress']==target['address']==building['parcel_address']
   assert review['displayAssumedHeightM']==target['display_height_assumed_m']==building['display_height_m']
   assert target['area_input_m2']==building['area_m2'] and target['ring_vertices']==len(building['points'])
   check=ROOT/review['sourceSnapshotCheck'];assert hashlib.sha256(check.read_bytes()).hexdigest()==review['sourceSnapshotCheckSha256'];proof=json.loads(check.read_text())
   assert proof['id']==identity and proof['worldPointsSha256']==review['sourceGeometrySha256'] and proof['inputRingToWorldMaxDistanceM']<.000001
   assert proof['officialHeightM'] is None and proof['displayAssumedHeightM']==review['displayAssumedHeightM'] and proof['independentFieldMeasurement'] is False
   targets_path=review['sourceTargets'];assert hashlib.sha256((ROOT/targets_path).read_bytes()).hexdigest()==hashes[targets_path]==proof['sourceTargetsSha256']
   target_input=next(t for t in json.loads((ROOT/targets_path).read_text()) if t['id']==identity)
   assert target_input['ringLonLat']==proof['inputRingLonLat'] and target_input['officialHeightM'] is None and target_input['displayAssumedHeightM']==review['displayAssumedHeightM']
   metadata_path=review['captureMetadata'];assert hashlib.sha256((ROOT/metadata_path).read_bytes()).hexdigest()==hashes[metadata_path]
   metadata=json.loads((ROOT/metadata_path).read_text());assert metadata['schema']=='batch20-capture-v1'
   photo_records={i['file']:i for i in metadata['new_images'] if i['kind']=='street'}
  else:
   assert case['status'].startswith('HOLD_')
   assert case['candidate']==identity and case['source_name']==review['sourceName']
   assert case['official_attributes']['preserved'] is True and case['official_attributes']['A16_m']==review['sourceHeightM'] and case['official_attributes']['A26_floors']==review['sourceFloors']
   check=ROOT/review['importerCheck'];assert hashlib.sha256(check.read_bytes()).hexdigest()==review['importerCheckSha256'];proof=json.loads(check.read_text())
   assert proof['id']==identity and proof['rawToWorldSymmetricDifferenceM2']<.000001 and proof['rawRecordFields']['A25']==review['sourceName'] and proof['worldPointsSha256']==review['sourceGeometrySha256']
  for photo in review['photos']:
   relative=Path(photo['file']).relative_to(Path(record).parent).as_posix()
   if is_batch32 or case.get('schema')=='batch20-findings-v1':
    capture=photo_records[relative];assert photo['url']==capture['url'] and photo['month']==capture['displayed_month'] and photo['provider']==capture['provider']
   else:assert relative in case['evidence']
   assert hashlib.sha256((ROOT/photo['file']).read_bytes()).hexdigest()==hashes[photo['file']]
  building_reviews.append({k:review[k] for k in ('buildingId','sourceName','sourceHeightM','sourceFloors','sourceAddress','displayAssumedHeightM','status','description','physicalIdentityConfirmed','heightFieldMeasured') if k in review})
summary['buildingSourceAssociationHolds']=len(building_reviews)
out={'version':1,'datasetId':manifest['datasetId'],'geometryRevision':manifest['geometryRevision'],'scope':'Model conflicts and source uncertainty; not proof of actual outage, danger, duplicated physical assets or absence.','summary':summary,'inventory':inventory['summary'],'lights':quality,'buildingIntersections':report['building_collisions'],'buildingSourceReviews':building_reviews,'evidenceReport':a.audit,'inventoryEvidenceReport':a.inventory,'positionsModified':False}
(data_dir/'source-quality.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(json.dumps(summary,ensure_ascii=False))
