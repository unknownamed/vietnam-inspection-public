# 검토된 연구실 레시피와 연구 관리 루프 연결

기존 `ResearchController`는 계획·중복 방지·비용·실패·평가 계약을 SQLite에 보존하고, `ResearchService`는 기존 API와 프론트의 시작·중지 조작을 소유한다. 기존 자율 후보 경로는 `CandidateCpuRuntime`과 WSL 격리 실행에 연결돼 있다. 실제 D-FINE TRAIN/DEV 부모 CLI는 별도의 소유·자원·원시 영수증 검증을 수행하므로 subprocess 종료 코드만 기존 루프의 성공으로 변환할 수 없었다.

새 `mnc_harness/reviewed_lab_bridge.py`는 검토된 고정 레시피 한 건을 기존 루프에 연결한다. `ReviewedLabRecipe`의 메서드·구현·데이터·평가 계약 지문과 정확히 맞는 계획만 받는다. 모델 출력이나 HTTP가 명령·소스 경로·분할·임계값을 지정할 수 없다. 새 코드를 생성·수정하는 자율 개선은 기존 후보 경로의 책임이며, 이 연결부가 수행했다고 표시하지 않는다.

`create_reviewed_lab_research(...)`는 실제 `CodexPlanningProvider`, 취소 가능한 Codex CPU 실행기, 고정 연구실 실행기, `ResearchController`, `ResearchLoop`, `ResearchService`를 조립한다. 반환된 `service`는 기존 `create_app(..., research_service=...)` 주입 경로에 연결할 수 있다. 조립은 프로세스·AI·SSH를 시작하지 않는다. 연구와 연구실 실행 권한이 모두 있어야 하며, 생산 그래프는 명시적 시험용 어댑터를 허용하지 않는다.

현재 DEV 부모·wrapper 등록 SHA는 `None`이다. 따라서 실행 권한을 주더라도 readiness가 닫혀 있다. TRAIN V4와 DEV V2의 역사적 고정 프로파일은 CPU 복구 실패 이전 계약에 묶여 있으므로, 이후 실제 복구 성공·새 프로파일 검토 없이 활성화해서는 안 된다. 실제 연구실 실행이나 성능 측정은 이 작업에서 수행하지 않았다.

## 실제 실행·영수증 경계

실행기는 정확한 프로젝트 `.venv/Scripts/python.exe`의 경로와 SHA, 부모 소스·wrapper 소스·고정 CLI 인수를 묶는다. 로컬 부모는 실행 전부터 private Windows Job에 배정되고 breakaway를 허용하지 않는다. 출력은 버리고 원본 파일의 SHA와 검증 함수를 사용한다. 별도 `reviewed-lab.sqlite3`는 같은 계획·프로파일의 완료·실패·중단 예약을 재생하지 않는다. 원본 학습 장부와 비용은 초기화하지 않는다.

학습 완료는 고정 학습 부모의 `reconstruct_spec`·`classify_chunk`와 DEV 부모의 실제 게시 체크포인트 검증을 다시 통과해야 한다. 종료된 행이 없더라도 `active_job_id`가 남으면 정리는 미확인이다. 이전 행의 순서나 보존된 비용이 사라지면 실패한다. 깨끗하게 종료된 일부 학습 chunk는 완료된 실험으로 바뀌지 않으며 DEV를 시작하지 않는다.

DEV는 고정 부모의 `evaluate_complete`를 다시 호출해 일곱 배치의 요청·원시 예측·별도 scoring projection·체크포인트·실행 커널·런타임·실제 NVML/프로세스 정리 증거를 재검증한다. 저장된 결과 바이트와 재계산 결과도 같아야 한다. 전체 175장(양성 53·정상 122·GT 93)이 완료된 뒤에만 기존 공통 clean157의 `common_top5`(양성 35·정상 122·GT 59·고정 cohort SHA) counts를 컨트롤러에 전달한다. 일부 175 결과나 다른 cohort·region cap·라벨 노출 상태는 허용하지 않는다. 이 노출 DEV 결과는 FINAL이나 회사 제품군 전체 검증이 아니다.

## 취소

`tools/run-reviewed-lab-stage.py`는 별도의 고정 로컬 shim이다. private 요청에 결합된 작은 취소 마커를 감시하고 Python main thread의 SIGINT 처리기를 호출한다. 기존 부모의 finally가 SSH lease EOF와 실제 외부 정리 감사를 수행하도록 한다. Windows CTRL_BREAK가 기존 부모에서 지원된다고 가정하지 않는다. 마커 쓰기 중 잠시 보이는 불완전한 바이트는 watcher를 종료하지 않고 다시 읽는다.

취소 요청 자체는 프로세스 종료·SSH 응답을 기다리지 않는다. 실행 스레드는 부모의 정리 경로를 최대 90초 기다린 뒤 필요한 경우 자기 private Windows Job만 종료한다. 이는 SSH 연결과 lease를 닫는 로컬 보호 조치이며 연구실 정리 성공을 증명하지 않는다. 실제 unit/PID/cgroup/NVML 영수증이 없거나 UUID 예약이 남으면 정리는 결측으로 보존하고 다음 실행과 서비스 lease 해제를 차단한다. 원격 타인 프로세스를 종료하지 않는다.

기존 서비스의 UI join 상한은 30초다. 외부 정리 감사가 그보다 오래 걸리면 서비스는 취소 시간 초과 hold를 표시하며, 작업 스레드와 영수증은 계속 소유한다. 프로세스가 끝났다는 이유로 자동 승인하거나 hold를 해제하지 않는다. 이후 별도 실제 정리 확인과 명시적인 상태 조정이 필요할 수 있다.

## 사용량과 검증 범위

계획기의 토큰은 실제 transport 영수증 그대로 기록한다. 사용량이 없으면 `planner_usage_unknown`으로 멈추며 0으로 채우지 않는다. 검토된 고정 TRAIN/DEV CLI에는 LLM 호출이 없으므로 단계 영수증은 `no_token_meter_applicable`과 소스 프로파일 근거를 보존한다. 기존 컨트롤러의 정수 전용 필드에는 이 알려진 비적용 상태만 0으로 호환 투영한다. 일반적인 미확인 사용량에는 적용하지 않는다.

검증된 부모 보고서의 작업 경과 시간은 `vision_job_wall_seconds`로 따로 기록한다. 여기에 무결성 검사와 부모 감사 시간이 포함될 수 있다. GPU kernel 사용 시간은 관측하지 않았으므로 `vision_gpu_seconds=None`을 유지한다. 관측되지 않은 시간이나 실패 비용을 0으로 기록하지 않는다.

27개 새 검사와 59개 기존 연구/서비스/취소 검사, 총 86개가 통과했다. 실제 로컬 private Windows Job 시험 두 개는 네트워크·모델을 사용하지 않는 명시적 시험 부모다. 하나는 자식 정리 0개와 원격 정리 미확인 보존을, 다른 하나는 실제 shim의 불완전 마커 재시도·main-thread SIGINT·부모 finally 실행을 확인한다. 이것은 연구실 GPU 실행 성공이나 자동 개선 성능의 증거가 아니다.

남은 활성화 조건은 새 실제 복구 증거와 TRAIN/DEV 프로파일의 검토·등록, 서버가 고정한 레시피/계획 범위의 일치, 실제 계획기·취소·사용량 경로 연결이다. 소스 동결·검사 결과는 `qa-output/reviewed-lab-bridge-contract.json`에 기록한다.
