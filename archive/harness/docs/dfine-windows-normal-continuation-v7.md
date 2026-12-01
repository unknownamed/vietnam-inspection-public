# Windows 정상 연속 학습 V7

V7은 같은 `72403…` 학습의 정상 chunk를 잇는 소스다. 실제 V6의 검증된 700/11090·커서11,112 보고서 `5481d379…`, 여섯 행 스냅샷 `0913d866…`, Root 정책 검토 `ca8d6441…`를 고정 등록했다. 원래 장부 사본은 같은 바이트로 새 QA 경로에 보존한다. 기본 실행은 아무 작업도 시작하지 않는다. 이 소스 작업에서 V7 모델·GPU·서비스를 실행하지 않았다.

새 파일은 contract V7, worker V7, parent V7, activation V7 및 두 설정이다. 기존 A5, IO25, V6, 12 GiB native Job, 부모 가디언, CONTROL 게시기, allocator 6 GiB와 live GPU 여유 4096 MiB는 바꾸지 않는다. 정상 정책은 입장 여유 9512 MiB, 호스트 입장 16 GiB/실행 중 4 GiB, CPU 4개, 관측 간격 5초를 유지한다. 정상 시간은 기존 정상 chunk의 soft 1620초/hard 1800초다. 실제 pilot 자료에 대한 Root 검토가 있어야 등록할 수 있으며 전체 학습 안전성·화면 안정성·메모리 여유분 축소를 검증했다고 표시하지 않는다.

작업자는 V6의 고정 700회 게시 후 중단 훅을 설치하지 않는다. IO25의 원래 deadline/cancel과 원래 A5 학습·손실·옵티마이저·RNG 복원은 유지한다. 고정된 V6 계측 소스의 입장·aggregate telemetry·display event 조회·원래 peak reset 1회 위임 함수만 재사용한다. 원시 계측 방법의 출처와 V7의 정상 실행 시간·진도 정책은 별개로 기록한다. sample 사이의 실제 peak 또는 다른 앱별 메모리 점유를 추정하지 않는다.

V6 predecessor는 **실제 검증된 첫 진도**다. 정상 deadline으로 700보다 앞선 저장점에서 끝나도 frozen V6 검증기를 통과한 `650 < updates <= 700` 팁을 그대로 사용한다. 700회 달성이나 별도 651회 capability를 요구·조작하지 않는다. 초기 원래 다섯 행과 실제 V6 행·비용·복구 링크·stage 원시 SHA·activation을 보존한다. V6의 live `ledger()`/activation `validate_success()`는 V7 행을 해석하지 못하므로 호출하지 않는다. 불변 여섯 행 스냅샷과 frozen V6 `classify()` 및 GPU/CPU 원시 stage·activation을 직접 재검증한다.

같은 `runtime/dfine-windows-training-v2/run.json`에만 새 행을 추가한다. 새 run이나 독립 잠금을 만들지 않는다. 매 실행·재시작은 원래 f0 TRAIN 잠금과 공통 로컬 mutex를 잡은 뒤 장부 전체 진도 사슬을 재생한다. 다음 입력은 마지막 완전 검증 행의 체크포인트와 보고서다. 공유 backend owner 기록도 이 보고서·페이로드·커서와 일치해야 한다. 활성 CPU/GPU UUID를 자원 사용 전에 저장하며, GPU 종료·실제 정리 후에만 CPU 전체 환경/입력/게시 payload 감사를 시작한다. 알려진 자원 부족은 새 행을 예약하지 않고 `waiting_resources`로 반환하며 같은 등록으로 다시 확인할 수 있다. 새 실패나 unknown cleanup을 자동 반복하지 않는다.

보고서와 행을 저장한 뒤 CAS 직전에 부모가 중단되면, 재시작은 원래 두 잠금 아래 해당 행의 완전한 증거와 정확히 같은 예약을 재검증한다. 그때만 소유를 해제하며 현재 팁을 한 번 갱신한다. 이미 CAS가 끝났다면 추가 쓰기 없이 확인만 한다. 다른 owner·변조·정리 결측은 보류한다. 원시 보고서·행·비용은 재작성하거나 중복 청구하지 않고 학습을 다시 실행하지 않는다.

`--execute --continue-until-complete`는 정상 자격을 통과한 chunk만 같은 등록으로 이어간다. 완료에는 실제 `2520/39920`, 커서 `epoch=40,index=0`, 원래 worker의 완료 결과와 GPU/CPU 정리가 필요하다. 반환 handoff는 정확한 최종 보고서·체크포인트·등록 SHA와 고정 DEV 범위만 담는다. DEV를 실행하거나 성능 자격을 부여하지 않는다. 후속 입장은 175개 전체 후 157개 공통 clean 평가를 유지해야 한다.

집중 검사 `tests/test_dfine_windows_training_v7.py` 31건이 통과했다. fake native/Job/telemetry와 임시 장부·registry로 복수 chunk와 재시작·완료 인계, 역사/비용 변조, 원래 reset 1회와 고정 중단 훅 부재, immutable V6 재생, 정책 결측, stale/unknown owner, CAS 전 중단 및 CAS 후 응답 유실을 확인한다. 실제 등록의 메타데이터 준비·6행 재생도 `.pth`·Torch·native·외부 프로세스 실행을 차단하고 확인했다. 실제 V7 모델·GPU·SSH·서비스 또는 실제 registry 조회·변경의 증거가 아니다.

검토한 실제 실행은 Root만 다음 entrypoint로 시작한다. 원래 두 잠금과 현재 backend owner/팁 검증은 이때 수행한다.

```powershell
.venv/Scripts/python.exe -B tools/run-dfine-windows-training-activated-v7.py --execute --continue-until-complete
```
