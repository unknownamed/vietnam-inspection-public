# Team 저장 semantic 분석의 복수 부위 검토

기존 승인 설치 환경·원 warm7 등록·원 저장소·저장 결과가 필요합니다. 이 입구는 별도 localhost 8900 CPU2/8GiB 화면이며, 기존 8897 warm 모델에 붙거나 신호를 보내지 않습니다. Git clone만으로 독립 실행되는 엔진이 아닙니다.

Root 승인 optional registration의 source_registration 3pin은 원본과 완전히 같아야 합니다. marker와 과거 결과가 참조하는 원 등록을 새 이름/상대 경로/새 JSON으로 바꾸지 않습니다. 원 모델/정책/source graph는 그대로 유지합니다.

`run-owned-Team-multi-roi-session-v1.py --operator-registration <승인 JSON> --sha256 <SHA> --check`는 메타데이터만 읽습니다. 승인 후 `--launch`로 시작합니다. 새 unused out_dir UUID가 필요합니다. STOP/END_UI_SESSION은 새 CPU 세션 폴더에만 쓰며, 원 드레인과 controller idle 후 자기 Job을 정리합니다. 원 warm 서비스의 STOP/retire 경로를 호출하지 않습니다.

표시는 원 semantic PNG의 부위별 픽셀 수입니다. 개별 결함 instance/정상/유형/확률을 만들지 않습니다. 새 검사·모델 preload는 0입니다. 소스 준비만으로 실제 브라우저/보고서 검증 완료를 주장하지 않습니다.
