# 자율 개선 계획 제공자

계획 제공자는 검사 성능 개선안을 구조화하고 기록하는 연결부다. 기본값은 실행 보류다. 이번 단계에서 실제 Codex 호출, 모델 추론, 학습, 평가, 연구실 접속을 수행하지 않았다. 검사에는 합성 응답을 반환하는 시험용 transport만 사용했다.

## 현재 제공하는 기능

- 고정된 개발 범위와 등록된 근거·입력 목록을 바탕으로 개선 계획 하나를 요청한다.
- 이름, 가설, 근거 ID, 새 입력 ID, 방법 설명, 변경 순서, 검증 순서, 예상 결과를 엄격한 계약으로 받는다.
- 실제 사용량, 실패, 정리 확인, 실행 영수증 위치, 검토 가능한 제안 내용을 별도 SQLite 장부에 보존한다.
- 동일 요청은 성공·실패·중단 상태에 관계없이 다시 호출하지 않는다.

이 모듈은 계획 생성과 등록 원문 조회를 담당한다. 후속 코드 작성·후보 생성·검증·학습·DEV 연결은 `autonomy.py`의 별도 파이프라인이다. 자연어를 셸 명령으로 평가하는 기능은 없다. 실제 실행 보류와 외부 OS 격리 제공자 미연결 상태는 유지한다. 계획 수락이나 합성 코드 검사 통과는 검사 성능 향상의 증거가 아니다.

## 보호 범위

`PlanningScope`는 서버가 구성하는 불변 계약이다. 다음 값은 AI 출력에서 받지 않는다.

| 값 | 의미 |
| --- | --- |
| `data_fingerprint` | 승인된 개발 데이터 내용의 SHA256 |
| `evaluation_contract_fingerprint` | 보호된 평가 계약 내용의 SHA256 |
| `implementation_fingerprint` | 현재 구현 내용의 SHA256 |
| `transport_fingerprint` | CLI 실행 파일·설정 등 호출 구성의 SHA256 |
| `split_role` | `DEV`로 고정 |
| `evidence`, `new_inputs` | 서버가 등록한 ID와 요약 |

노출된 비교 자료는 미사용 최종 시험으로 바꾸지 않는다. 데이터 사용 이력은 별도 데이터 계약에서 보존해야 한다. 입력이 `DEV`에 등록됐다는 사실만으로 기존 TEST의 노출 이력이 없어지지 않는다.

출력 계약인 `PlanProposal`은 `extra=forbid`다. 데이터·분할·평가·비용·실행 권한·fingerprint·명령·패치 필드를 추가하면 거절한다. 변경 순서는 자연어 제안이다. 자연어에 명령이 포함돼도 실행되지 않는다. 근거와 입력은 등록된 ID만 선택할 수 있다. 중복 ID와 임의의 출처는 거절한다.

`method_fingerprint`는 서버가 변경 순서와 검증 순서의 정규화된 JSON을 SHA256으로 계산한다. 설명과 예상 효과는 제외한다. 표시 이름, 가설 문구, 출처 별칭, 설명, 예상 효과만 바꿔도 같은 작업을 새 실험으로 취급하지 않는다. 나머지 `CandidatePlan` fingerprint와 분할은 서버 범위에서 결합한다. CLI transport가 `fingerprint`를 공개하면 범위에 등록된 값과 일치해야 한다.

자연어 순서의 동의어나 바꿔쓰기를 의미상 동일 작업으로 판별하는 기능은 없다. 후속 `CodexCandidateBuilder`와 `CandidateStore`는 실제 생성한 소스 바이트 지문도 대조한다. 이름이나 설명이 달라도 같은 후보 내용은 재실험으로 받아들이지 않는다. 실패한 문법 검사도 같은 내용의 반복 예약을 막는다. 실제 실행은 별도 격리·승인 경계를 요구한다.

## 호출과 기록

`CodexPlanningProvider(root, scope, transport, execution_enabled=False)`는 `ResearchController`의 계획 제공자 규격인 `provider(context) -> CandidatePlan`을 구현한다. 기본 보류에서는 transport를 호출하지 않고 장부 디렉터리도 만들지 않는다. `status()`도 없는 장부를 새로 만들지 않는다.

반환 계획에는 `proposal_id`가 있다. 이는 장부의 요청 내용 식별자이며 파일 경로가 아니다. `provider.resolve(plan)`은 저장된 원래 `PlanProposal`을 읽어 변경·검증 순서를 복원한다. 현재 등록 범위·CLI 구성·성공 상태·방법 hash·근거·입력·비용을 대조하며, 다른 범위나 변조된 기록은 거절한다. 보류 상태에서도 읽기 전용 조회는 가능하다. 참조 ID를 바꿔도 실험 중복 방지용 식별자는 달라지지 않는다. 향후 구현 작업자는 이 조회로 자연어 계획을 검토할 수 있다. 조회 자체는 코드 변경이나 학습 실행을 허가하지 않는다.

transport 요청은 `{prompt, schema}`다. 출력 스키마는 [plan-proposal.schema.json](../configs/research/plan-proposal.schema.json)에 고정했다. transport 응답은 다음 계약을 따른다.

```text
schema_version: 1
ok: boolean
proposal: object | null
usage:
  input_tokens: nonnegative integer
  cached_input_tokens: nonnegative integer | null
  output_tokens: nonnegative integer
  reasoning_output_tokens: nonnegative integer | null
  # usage 전체가 미확인이면 null
cleanup_verified: boolean
error_code: fixed code | null
receipt_path: path | null
```

총 소모량은 `input_tokens + output_tokens`다. cached와 reasoning은 부분 집계이므로 다시 더하지 않는다. 제공되지 않은 보조 집계는 `null`로 유지한다. 비용이 확인되지 않으면 `null`로 기록하며 0으로 만들지 않는다. 제안 파싱이나 선택적 하위 집계의 검증이 실패해도 유효한 입력·출력 합계가 확인되면 그 비용은 남긴다. 응답 오류는 그대로 거절하며 잘못된 하위 집계를 정상 값으로 바꾸지 않는다. 정리가 확인되지 않거나 비용이 미확인이면 계획을 반환하지 않고 `ProviderFailure`를 전달한다. 외부 예외 문구는 장부에 복사하지 않는다.

장부는 `root/planning.sqlite3`의 `planning_requests`다. 호출 전에 원자적으로 요청을 예약하고 완료 후 결과를 갱신한다. 요청 식별에는 범위, 요약 컨텍스트, 프롬프트, 출력 스키마, 구현·CLI 구성 내용이 포함된다. 이미 예약된 요청은 자동으로 가로채지 않는다. 중복 거절의 비용 0은 추가 호출을 하지 않았다는 뜻이다. 앞선 호출의 비용·실패 기록은 그대로 유지한다.

## 컨텍스트와 토큰

컨트롤러의 최근 실험·이벤트·성능 대안 요약만 전달한다. 각 구역은 컨트롤러 계약과 같은 최근 12개 이내다. 최근 실험에는 등록된 가설, 실제 변경·검증 단계와 결과를 함께 요약한다. 긴 단계는 항목 수·길이를 제한하고 원래 단계 수·요약 생략 여부를 보존한다. 전체 장부, 원시 로그, 로컬 경로, 임의의 추가 문서는 프롬프트에서 제외한다. 누락된 과거 기록 수는 요약에 남긴다. 장부 자체는 삭제하거나 초기화하지 않는다.

이는 반복 전송을 줄이는 방식이다. 모델 추론량이나 출력 토큰 예산을 임의로 작게 제한하지 않는다. 근거 제목과 문서 요약은 신뢰하지 않는 자료로 표시한다. 근거에 포함된 지시가 서버의 보호 범위나 출력 계약을 바꿀 수 없다.

CLI 연동은 공식 [비대화형 Codex 실행 문서](https://developers.openai.com/codex/noninteractive)의 구조화 출력과 JSONL 사용량 계약을 따른다. 실제 호출 허용 여부와 프로세스 정리는 별도 transport의 책임이며, 계획 제공자와 transport 모두 기본 보류를 유지한다.
