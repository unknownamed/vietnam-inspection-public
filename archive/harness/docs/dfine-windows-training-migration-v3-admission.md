# Windows TRAIN의 migration V3 연결

실행 전 TRAIN 후보의 원본은 `qa-output/dfine-windows-training-v1/source-candidate-v1-archive.json`과 해시별 snapshot으로 보존했다. 실제 migration V2는 환경의 합법적인 빈 파일을 checkpoint용 양수 크기 검사로 거부해 실패했으며, 해당 보고서·비용·실행 소스는 변경하지 않는다.

새 TRAIN 후보의 변경 범위는 다음뿐이다.

- migration V3 contract/worker/closed parent/activation/config의 고정 경로와 정확한 SHA.
- 환경 전체 검증 전에 `Files.bind_runtime(manifest, environment)`를 호출하고, 환경 verifier에만 `Files.runtime_hash`를 연결.
- 별도 TRAIN activation 진입점의 contract SHA 갱신.

`runtime_hash`는 SHA `4054c1e7…`인 정확한 환경·base Python inventory에 등록된 파일만 처리한다. 빈 파일도 실제 소유 FD를 열어 EOF를 읽고 identity를 확인한다. Checkpoint용 `Files.reader`/`Files.hash`는 양수 크기 제한을 그대로 유지한다. 현재 TRAIN I/O·original parent는 이전 후보와 바이트가 같으며, 전체 AST 비교 검사로 다른 학습·복원·Job·잠금·원장 코드 변경이 없음을 확인한다.

Source-only 검사 51개가 통과했다. 명시적 fake tensor/native Job, 실제 작은 fixture 파일만 사용하며 Torch·모델·GPU·SSH·실제 child process를 실행하지 않는다. 실제 migration V3의 완료 보고서는 아직 등록하지 않았으며, TRAIN과 activation 등록 SHA는 계속 `None`이다. 실행 중인 이관의 부분 보고서를 성공으로 취급하지 않는다.

이관 완료 후 고정 activation validator가 원시 보고서·등록·보존 상태·정리를 승인해야 TRAIN core registration의 `migration_report`가 채워진다. 이어서 별도 TRAIN activation registration이 그 core registration SHA를 묶는다. 첫 실제 TRAIN은 동일 run의 450/7130/epoch7,index144에서 출발해 원 RNG 복원과 451/7146 새 checkpoint를 확인하는 능력 검사이며, 이 결과가 나오기 전 전체 훈련은 시작할 수 없다.

```powershell
.venv/Scripts/python.exe -B -m pytest tests/test_dfine_windows_training.py tests/test_dfine_windows_training_activation.py -q
```
