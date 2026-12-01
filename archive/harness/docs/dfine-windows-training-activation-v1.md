# Windows TRAIN 고정 등록 연결

기존 36개 순수 검사 대상 TRAIN 소스 네 개는 그대로다. 새 `tools/run-dfine-windows-training-activated.py`가 정확한 core parent와 contract 바이트를 검증해 컴파일하고, 고정 activation JSON에 지정된 core registration SHA만 전달한다. CLI로 소스·모델·등록 경로를 바꿀 수 없다.

실제 transfer V3는 검증됐지만 **실제 CPU migration V2와 Windows 450→451 재개 능력은 아직 미검증**이다. 따라서 실행 등록 SHA는 `None`이고 활성 config는 게시하지 않았다. `qa-output/dfine-windows-training-v1/registration.pending-qualified-transfer-v3.json`은 이관 보고서가 비어 있는 유효하지 않은 준비용 데이터다. 기존 pending 파일과 source-readiness는 보존한다.

새 진입점은 Job·GPU 제한·잠금·I/O·수학·원장 함수를 교체하지 않는다. 기존 parent의 QA 쓰기 함수에만 별도 activation provenance를 추가하며, GPU stage·CPU stage·전체 attempt 보고서가 실제 진입점/activation 등록/core 등록을 밝힌다. 원 source registration의 parent SHA를 새 wrapper SHA인 것처럼 바꾸지 않는다.

독립 `validate_success(report, context=...)`는 원장 전체의 원 LAB history·비용·재개 링크를 기존 `ledger()`로 재생하고, 기존 `classify()`를 다시 호출한다. 각 stage의 별도 원시 보고서 SHA와 activation provenance도 대조한다. 원시 보고서나 원장 상태를 수정하거나, 로컬 process 종료를 원격/GPU 정리로 승격하지 않는다.

실제 CPU 이관이 검증된 뒤에는 그 원시 path/SHA를 core registration에 넣고, core registration의 SHA를 별도 activation registration에 넣는 순서다. 두 config와 wrapper의 최종 SHA를 루트가 검토한 뒤에만 실행할 수 있다. 첫 실행은 한 번의 재개 업데이트와 새 immutable checkpoint에 한정하며, 이를 검증한 다음에만 전체 훈련 연속 실행을 허용한다.

```powershell
# 현재는 등록 결측으로 시작 전 닫힘
.venv/Scripts/python.exe -B tools/run-dfine-windows-training-activated.py --execute
.venv/Scripts/python.exe -B tools/run-dfine-windows-training-activated.py --execute --continue-until-complete

# 실제 모델·GPU·native child·SSH 없는 명시적 fixture 검사
.venv/Scripts/python.exe -B -m pytest tests/test_dfine_windows_training.py tests/test_dfine_windows_training_activation.py -q
```
