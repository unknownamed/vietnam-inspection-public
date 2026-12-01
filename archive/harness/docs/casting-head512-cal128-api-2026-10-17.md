# Casting TRAIN512 이미지 판정 API12

고정 DINOv3-7B의 Casting TRAIN512 head200/CAL128을 별도 개발 페이지에 연결하고, 원본512×512 전체화면 한 장에서 실제 query와 KO/VI 보고서를 확인했다. 기존 TRAIN256 API10/표시11, 정상 참조 검사와 R18 제품은 보존한다. 기본 제품을 자동 교체한 것이 아니다.

작업자는 사진과 ROI 기준 버전을 선택하고 전체화면 ROI를 확정한 뒤 검사한다. 고정 head `1010f24a…`와 TRAIN512 전용 표준화, 정상 CAL128의 MAX logit `-2.891763687133789`를 사용하며 strict `>`로 판정한다. API JSON·보고서는 이미지 판정과 작업자 판단을 구분한다. 위치·유형·확률은 미산출 상태를 유지하고, 의심 박스를 만들지 않으며 확정 ROI만 파란 점선으로 표시한다.

실제 pilot은 새 inspection·기준 버전 선택·ROI 확정 후 POST 한 번으로 새 공식7B forward 1회를 수행했다. query는77.516초, HTTP는83.359초였고 보존 clean mean4096 SHA와 고정 CPU logit의 오차는0이었다. REF/CAL 재계산·optimizer 갱신·자동 재시도는0회다. 한국어/베트남어 보고서의 TRAIN512·cut·판정과 작업자 화면을 실제 브라우저에서 확인했다. 기존 확정 전 차단·재호출 재사용·ROI 변경 무효화·과거 이력 검증은 보존된 동일 구현의 검증을 재사용했으며 이번에 전체 회귀를 다시 실행했다고 주장하지 않는다.

원격 query의 두 소유부재·GPU 정리·source-post·SSH 종료를 확인했다. 로컬 서버의 최초 종료 기록은 Job 잔여0·source-post 성공이었지만 즉시 포트 닫힘 확인이 실패해 launcher가 exit1로 끝났다. 그 원 실패를 보존했고, 후속 읽기에서 소유 PID 부재와8793 리스너0을 확인했다. 추가 모델 실행이나 강제 종료는 없었다. 모든 launcher 검사가 처음부터 통과한 것으로 바꾸지 않는다.

같은 노출 DEV32는 TP16/FN0/FP0/TN16, 추가 DEV128은 TP64/FN0/FP0/TN64이며 각각 AUROC1.0인 A512 개발 프로필이다. 이는 작은 반복 노출 공개 DEV의 이미지 판정 범위다. 위치·지원 유형·임의 ROI·다른 해상도·다른 제품·독립 FINAL·현장 성능은 검증하지 않았다. 기존 CAL의 known300 TEST alias3장, TRAIN 노출과 촬영/세션 독립성 unknown도 유지한다. [A와 제한 본체 적응 B의 실제 비교](casting-unlabeled-backbone-adaptation-2026-10-17.md).

실행에는 기존 호환 환경·공식 모델 자산·고정 head·검토된 소스 동결 등록과 소유 입력 broker가 필요하다. 이 자료는 Git에 포함하지 않으므로 저장소 복제만으로 실행되지 않는다. 준비된 개발 작업공간에서 아래의 동결 파일 자리를 실제 Root 검토 API12 등록으로 바꾼다.

```text
.venv/Scripts/python.exe -B tools/run-casting-head512-image-api-v12.py --source-freeze <ROOT_REVIEWED_API12_FREEZE> --data-dir runtime/casting-head512-image-api-v12 --port 8793 --check-display-only
.venv/Scripts/python.exe -B tools/run-casting-head512-image-api-v12.py --source-freeze <ROOT_REVIEWED_API12_FREEZE> --data-dir runtime/casting-head512-image-api-v12 --port 8793
```

첫 명령은 소스·표시 경로만 확인하며 모델 query나 서버를 시작하지 않는다. 둘째 명령의 화면은 `http://127.0.0.1:8793`이다. 서버는 로컬 CPU 표시 계층이며 검사 시에만 고정 원격 query를 호출한다. 실행 주체는 실제 소유·자원·보호 조건을 확인하고 세션 종료 후 소유 Job·자식·포트를 정리한다. 이전 API store를 새 namespace로 옮겨 이력을 가장하지 않는다.
