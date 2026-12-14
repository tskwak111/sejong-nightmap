# Vercel 공개 시연본

공개 주소: https://jochiwon-nightmap.vercel.app/

배포 프로젝트는 현재 Vercel 계정의 `taesungkwak/jochiwon-nightmap`입니다.
배포 결과와 실제 브라우저 검증은 `output/vercel-deployment-20261031/`에 보관합니다.

현재 웹의 브라우저 실행 파일만 무손실 압축해 업로드하고, Vercel 빌드에서 원래 파일을 복원한 뒤 SHA256을 확인합니다. 원본 사진·Blender·테스트·로컬 서버·인증 자료는 공개 출력에 포함하지 않습니다. 현재 전체 다섯 구역과 조명 계산은 브라우저에서 실행됩니다.

프로젝트 루트에서 배포 묶음을 갱신합니다.

```sh
python3 scripts/prepare_vercel_release.py
```

배포할 버전을 확인한 다음 실행합니다.

```sh
vercel deploy --cwd deploy/vercel --prod --yes --project jochiwon-nightmap --scope taesungkwak
```

로컬 수정은 공개 사이트에 자동 반영되지 않습니다. 각 배포는 준비 시점의 스냅샷입니다. 기존 야간 모델 개선 자동화에는 외부 재배포를 허용하지 않았습니다.

시나리오·현장 기록은 각 브라우저의 저장소에 보관됩니다. 로컬 주소와 공개 주소는 저장소가 달라 기존 기록은 앱의 파일 내보내기/가져오기로 옮깁니다. 실제 시설 제어·실측 lux·다중 관리자 공유 데이터베이스는 연결되어 있지 않습니다.
