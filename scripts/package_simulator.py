"""Package the offline web runtime, excluding private source photographs/tests."""
import argparse,json,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument('--output',default='output/lighting_controls_20261029/nightmap-web-offline.zip');args=parser.parse_args();out=(ROOT/args.output).resolve();out.parent.mkdir(parents=True,exist_ok=True)
quality=json.loads((ROOT/'simulator/data/source-quality.json').read_text());inventory=quality['inventory']
readme=f'''세종 나이트맵 웹 시연용 패키지

Mac에서 압축을 푼 뒤 나이트맵 실행.command를 더블클릭하세요. Python3가 필요합니다.
Windows/Linux에서는 이 폴더에서 python3 simulator/serve.py 를 실행한 후 http://127.0.0.1:8765/ 를 여세요.
인터넷 연결 없이 시뮬레이션을 사용할 수 있습니다.
전체 지도에서 모델 광원{inventory['modeledExistingEmitters']}개와 다섯 구역별 변화를 확인합니다. 원본 보안등{inventory['publicSourceRows']}기록을 같은 좌표{inventory['publicUniqueCoordinates']}곳으로 묶어 대표 광원{inventory['modeledPublicEmitters']}개로 계산하며 OSM{inventory['modeledOsmEmitters']}·사진 위치 후보 광원{inventory['modeledPhotoCandidateEmitters']}·간판등{inventory['modeledPhotoSignEmitters']}가 추가된 모델입니다. 실제 가로등 총수는 미확정입니다. 전체3D는 건물·지형·농경지 개략 형상과 분석 히트맵을, 대표 구간은 상세 야간3D를 표시합니다. 상세 구간도 주변 이어 보기를 켜면 다른 동네까지 배경이 연결되며, 밝기 분석 범위는 선택한 구역입니다.
조명을 선택하고 켜기/끄기, 소수점 출력, 방향/각도를 바꿔 전후 비교하세요.
실측 lux나 실제 시설 원격 제어가 아닙니다. 화면의 자료와 가정을 확인하세요.
위치 자료 점검에서 건물 안에 있는 조명 좌표{quality['summary']['headsInsideModeledBuildings']}개를 확인할 수 있습니다. 실제 설치 위치·고장 여부는 확인되지 않았으며, 해당 좌표는 임의로 이동하지 않았습니다. 사진 보정 위치·높이는 해당 조명 정보에서 별도로 표시하며 현장 측량값이 아닙니다.
현장 기록과 시나리오는 각각 파일로 내보내 보관하세요. 호환되지 않거나 읽을 수 없는 기존 저장 자료는 원문 백업으로 보존하며, 백업 버튼으로 내보낼 수 있습니다.
Blender 편집 파일과 NAVER 원본 사진은 이 웹 전용 패키지에 포함하지 않았습니다. 원 프로젝트에서 별도로 확인하세요.
'''
count=0
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in sorted((ROOT/'simulator').rglob('*')):
        if not p.is_file() or 'tests' in p.parts or '__pycache__' in p.parts:continue
        z.write(p,'nightmap/'+str(p.relative_to(ROOT)));count+=1
    z.write(ROOT/'나이트맵 실행.command','nightmap/나이트맵 실행.command')
    z.writestr('nightmap/먼저 읽기.txt',readme)
with zipfile.ZipFile(out) as z:assert z.testzip() is None
print('OFFLINE_WEB_PACKAGE',out,'runtime files',count,'bytes',out.stat().st_size)
