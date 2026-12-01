# D-FINE 처리량 비교: 고정 보고서에서 읽을 값

첫 LAB 회차의 동결 검증과 별도 장부 복구를 완료했다. 700→800회·1,590회 확정 crop 노출이1,730.589초에 저장됐고, 미저장6회·체크포인트 뒤111회 관측 노출은 원장에 유지한다. attempt 기준 연구실3.467 updates/분은 로컬 V6의3.833보다 낮았다. 이번 한 회차에서 연구실의 속도 우위는 확인되지 않았다. 순수 모델 시간·일반 하드웨어 우열·정확도 차이는 이 비교로 판단하지 않는다. [실제 비교 QA](../qa-output/dfine-throughput-comparison-v2.json)

## 관측 시간과 범위

| 구분 | Windows 완료 V6 | LAB 고정 core 보고서 |
| --- | --- | --- |
| 순수 모델 forward/backward/optimizer 시간 | `None`: A5 receipt에 독립 elapsed가 없음 | `None`: 독립 elapsed가 없음 |
| GPU 소유 stage 전체 | `gpu_stage.elapsed_wall_seconds` | `None`: guardian 끝 monotonic만으로 시작 시간을 복원하지 않음 |
| CPU 전체 ENV·TRAIN 입력·checkpoint 감사 | `audit_stage.elapsed_wall_seconds` | `None`: 외부 감사와 guardian post-exit 감사의 개별 elapsed가 없음 |
| checkpoint 감사만 | `None`: 위 CPU 전체 감사에 포함 | `None` |
| chunk guard만 | `None`: GPU stage 안에 포함 | `None` |
| 원본·소스 upload만 | `None`: Windows 기준에 해당 SSH 단계가 없음 | `None`: 시작·종료 시각을 별도로 기록하지 않음 |
| attempt 전체 | 바깥 `elapsed_wall_seconds` | 바깥 `elapsed_wall_seconds` |

`training_compute_deadline_seconds`, `spec.policy.max_runtime_seconds`, post-exit reserve는 **예산**이지 측정 시간이 아니다. 관측 간격·최대 reader 시간·PID start ticks도 학습 시간으로 바꾸지 않는다. Windows GPU stage는 import·전체 사전 감사·checkpoint restore/save·학습·보호·정리를 포함한다. 바깥 attempt 시간도 CLI 시작 전 준비·자원 대기 전체를 보장하지 않으므로 “프로그램 전체 소요”와 구분한다.

완료된 V6의 보존 값은 다음과 같다. 초기650/10300 → durable700/11090이므로 **50 optimizer updates, 790 committed crop exposures**다. crop 노출은 원사진790장이나 고유 사진 수가 아니다.

| 관측 | 실제 값 |
| --- | ---: |
| GPU 소유 stage | 629.062초 |
| CPU 전체 감사 | 151.750초 |
| attempt 전체 | 782.703초 |
| 위 두 stage 외 attempt 잔여 시간 | 1.891초 |
| durable updates / attempt 분 | 3.833 |
| committed crop exposures / attempt 분 | 60.559 |
| durable updates / GPU 소유 stage 분 | 4.769 |
| committed crop exposures / GPU 소유 stage 분 | 75.350 |

마지막 두 값은 compute-only 처리량이 아니다. LAB 같은 범위의 시간이 없으면 이를 LAB의 attempt 전체 처리량과 같은 열에서 속도 배수로 비교하지 않는다. 첫 LAB의 attempt 전체 처리량은 위 실제 비교 QA에 기록했다. LAB GPU 소유 stage 시간은 독립 측정값이 없어 해당 stage끼리의 속도 배수는 `None`이다.

## 다음 종료 보고서의 최소 추출

Windows는 `qualification.durable_checkpoint`, LAB은 검증된 `durable_checkpoint`에서 끝 counts를 읽고 `initial_resume` counts를 뺀다. qualified durable delta와 `elapsed_wall_seconds`가 유효할 때만 `60 * delta / elapsed`를 계산한다. 누락·bool·NaN·음수·0초는 `None` 또는 증거 오류로 유지한다. 실패 보고서의 미확정 진행을 qualified numerator로 더하지 않는다.

LAB `cost_summary`와 `post_exit_audit.progress_journal`의 `observed_crop_exposures`, `observed_optimizer_commits`, 마지막 관측 update, 마지막 durable update, partial tail은 별도 열로 보존한다. 관측 crop 수는 lower bound이고, checkpoint 이후 계산·중간 accumulation은 재개 가능한 진행과 다르다. 정상 pause도 손실 tail을 숨기지 않는다. LAB·Windows clock이나 서로 다른 프로세스 monotonic을 섞어 시간을 빼지 않는다.

일회성 LAB CPU 복귀는 **580.756504초**이며 그중 upload **26.438초**라는 보존 관측이 있다. 이 migration은 새 학습 update가 0이고, chunk별 비용에 반복 가산하지 않는다. 실용적인 backend 도입 비교가 필요하면 `일회성 복귀 + 이후 실제 종료 chunk 합계`를 별도 누적 열로 한 번만 합산한다. 개별 guard/audit 시간이 attempt 안에 포함되면 다시 더하지 않는다. 원래 실패·warmup·CPU 비용 원장은 유지한다.

## 다음 모델 선택 준비 상태

기존 [종료 계약](model-selection-decision-contract-2026-10-16.md)은 A=D-FINE40epoch 전체 DEV, B=DINOv3-7B 동결 backbone+TRAIN43 bbox 감독 head, C=동일 head·geometry의 DINOv3-L 대조군으로 닫혀 있다. D-FINE를 승자로 가정하지 않는다. A의 자격 있는 전체175/clean157 DEV 완료 뒤72시간 안에 실측 결과 또는 구체적 보류를 기록한다.

현재 저장된 계약에서 B/C의 weights 전체SHA·source commit·runtime·실행 등록·측정 peak·본 실험 예산은 모두 미등록이다. 조사한 `mnc_harness`, `tools`, `configs`, `requirements`, `runtime/model-assets` 경로에서 DINOv3/FCOS 실행 후보 파일도 확인되지 않았다. 이는 저장소 범위 관측이며 전역 계정의 접근 권한 부재를 단정하지 않는다. **성능 실패가 아니라 접근·구현·자원 준비 보류**다. 7B를 크기만으로 제외하지 않는다.

다음 준비는 새 후보 목록 추가가 아니라 기존24시간 접근 체크포인트의 상태 확정, 전체 weight SHA·라이선스·소스·runtime 핀, 양성43을 실제 사용하는 단일 head recipe, backbone별 한 번의 작은 capability와 사전 예산 등록이다. 7B BF16 가중치만 약12.510GiB이며 현재 local/LAB allocator 한도에 맞지 않으므로 별도 검토 예산/실측 offload가 필요하다. 실제 peak는 미측정이다. 이 문서에서 다운로드·약관 수락·네트워크·GPU 작업을 하지 않았다. 원래95%/2% 내부 목표,175/157·GT·c1·노출 이력은 그대로다.

정확한 원본 핀·산술·결측 열은 `qa-output/dfine-throughput-comparison-v1.json`에 보존한다.
