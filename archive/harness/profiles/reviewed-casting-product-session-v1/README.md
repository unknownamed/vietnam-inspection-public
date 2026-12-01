# Casting API14 전용 소유 실행 후보

원 7B+A512·native512 전체화면 ROI·CAL128 고정 정책의 제출용 진입구입니다. 기존 API14·모델·R18·과거 이력과 source freeze는 변경하지 않습니다. 현재는 **SOURCE_READY 독립 검토 후보**이며 실제 Casting 서버·취소·연속 검사 완료를 뜻하지 않습니다.

현재 사용할 후보는 `run-owned-casting-session-v2.py`입니다. 최초 `v1.py`와 첫 CPU 검사 실패는 SQLite 연결을 명시적으로 닫지 않은 문제의 기록으로 보존하며 실행·게시 대상으로 사용하지 않습니다.

```powershell
.venv/Scripts/python.exe -B profiles/reviewed-casting-product-session-v1/run-owned-casting-session-v2.py --session-registration <private-Root-registration.json> --sha256 <SHA256> --check
```

기본값과 `--check`는 metadata만 읽습니다. 앱·DB·포트·모델·SSH를 시작하지 않습니다. 실제 실행은 Root가 private registration·현재 자산·유한 기능 예산을 확정한 뒤 같은 명령에 `--launch`를 지정합니다. 이 parent는 사진 업로드나 검사 요청을 자동 생성하지 않습니다.

허용 scope는 `casting-api14` 하나입니다. 새 전용 `tools/run-casting-submission-product-v1.py`를 기존 Windows private Job(CPU2/8GiB) 안에서 loopback으로 실행합니다. Root가 원 API14 base freeze, 원84핀 prefix+새4핀의 Casting functional registration, 별도 composition supplement, 기능검사 budget2 및 외부 자산 metadata를 정확한 3핀으로 제공합니다. 이 profile은 예산을 늘리지 않습니다. 실제 검증 전에 미래 SHA를 추정하지 않습니다.

원 저장소는 `runtime/casting-head512-image-api-v12/<store>`입니다. 같은 저장소를 유지해 원 사진·ROI/reference revision·현재/과거 report를 보존합니다. 소유 판단은 DB의 `manual_roi_identity.document`와 `inspections.document`, request의 `store_binding_sha256`, 원 `images/<id>.png`의 SHA 및 서버가 저장한 owner/session/request/token audit를 함께 사용합니다. 파일명이나 사진 해시 하나만으로 다른 세션에 STOP을 보내지 않습니다.

종료는 새 `runtime/product-owned-sessions-v1/<UUID>/END_UI_SESSION`, 중단은 같은 폴더의 `STOP` 또는 Ctrl+C입니다. 새 admission을 닫고 active HTTP 0·검토된 controller idle을 확인합니다. 이 서버의 새 query에만 로컬 STOP을 쓸 수 있고, 정확한 prepared/report/broker/request/spec와 두 빈 자원 audit·UID/start/cwd/PGID/cgroup·source-post·SSH 종료를 확인한 뒤에만 private Job을 정리합니다. 원 runtime flag는 별도로 기록하며 runtimefalse/null을 결과 자격으로 승격하지 않습니다. 정상 결과의 기존 engine verifier는 그대로 엄격하게 검증합니다.

이전 scoped loader claim이나 overlay claim이 남아 있으면 앱/query 진입 전에 거부합니다. claim을 자동 삭제하거나 격리하지 않습니다. 알 수 없는 broker 전 실패는 pending으로 남기며 Thread 전용 ghost-closure 규칙을 Casting에 적용하지 않습니다. 검증되지 않은 closure·active controller가 있으면 강제 종료하지 않습니다.

가중치·사진·환경·credentials·Root 등록·실행 영수증은 공개 source에 포함하지 않습니다. Git clone만으로 독립 설치·배포가 완료됐다고 주장하지 않습니다. `local-check-*`와 원 실패 로그는 로컬 QA이며 게시하지 않습니다. `source-origin.json`은 기존 v7 소유 경계와 정확히 복사한 Windows 함수의 출처를 기록합니다.
