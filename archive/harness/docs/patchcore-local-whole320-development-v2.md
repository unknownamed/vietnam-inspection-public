# PatchCore whole320 V2: 임시 거리 메모리 축소

```powershell
.venv/Scripts/python.exe tools/run-patchcore-local-development-v2.py --execute
```

V1 parent·worker·extension과 실제 실패 원본은 보존한다. V1 작업 `00000000-0000-4000-8000-02f0f4676d42`는499장 특징과 coreset bank를87.031초에 완료했으나 TRAIN support-exclusion 임계값 단계의 broadcast squared-L2에서 GPU OOM으로 실패했다. 원시 보고서 SHA256은 `be3e0050363e4f7e93d64af7c985524efaf8f1289026730ab5944ea5422d8187`, 전체 비용은121.64초다. 실제 private Job cleanup0과 관찰한 모든 own GPU PID 부재는 확인됐지만, 임계값·DEV·runtime posthash는 완료되지 않았다.

V2는 새 디렉터리와 source profile로 정상499 bank를 다시 계산한다. 이전 bank를 채택하지 않는다.87초 재계산은 이전 산출물의 완료·runtime post검증이 없고 실제 OOM을 수정한 새 구현을 확인하기 위한 것이다. 이전 시도·비용·bank·부분 파일·원시 보고서를 변경하거나 초기화하지 않는다.

거리 계산의 query/support 블록만 **32×1024→8×256**으로 줄인다.1024차원 FP32 차이·제곱 텐서는 각각128MiB에서8MiB로 줄어든다. 실제 총 peak나 OOM의 정확한 allocator 원인을 이 계산만으로 확정하지 않는다. squared-L2는 여전히 각1024차원의 직접 차이를 제곱해 합산한 뒤 전체 support 최소값을 고른다. matmul 항등식·근사 NN·낮은 정밀도·score 정규화·확률 변환을 도입하지 않는다. 두 축의 블록 경계를 넘는 순수 scalar tensor fixture로 동등한 원시 거리와 same-image 제외를 확인했다.

기존 공식 feature/coreset 함수는 동결 상태다. seed22·선택 indices 규칙·all499 정상 membership·TRAIN q99/q99.5 engineering rule·원본 DEV175/clean157·native100/common5·좌표 map·모델 가중치는 유지한다. coreset 완료 후 자기 allocator만 synchronize/empty_cache한다. live model이나 타 작업은 변경하지 않는다. 단계 전후의 실제 allocated/reserved와 전체 run peak를 기록하고 **전체 peak는 startup 이후 초기화하지 않는다**. 실패 시에도 core 진단을 먼저 저장한 다음, 이미 초기화된 own allocator의 제한된 수치만 보충한다.

4GiB private Job·allocator0.30·CPU4·BELOW_NORMAL·최대4시간·GPU/RAM/disk 입장 및 실행 reserve·WDDM 신규 외부 PID 중단·전체 native Job 구성원 정리는 V1과 같다. 미확인 자원·실패·중단·timeout은 우리 Job부터 내린다. GT는 실제 정리와 전체 raw 결과 검증 이후 parent에서만 사용한다. confidence는 `None`이며 factory qualification을 주장하지 않는다.

실제 실행과 모델 수치는 root가 측정한다. Agent의 준비·검사는 Torch/모델/GPU/SSH 없이 수행했다. 기준 원문과 평가·임계값 한계는 `docs/patchcore-local-whole320-development.md`를 따른다.
