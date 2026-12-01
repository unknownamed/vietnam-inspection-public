# 공개 데이터 범위의 운영 등록

`operational_release.py`는 신뢰된 서버 소유자가 **하나의 고정 모델을 검사 API에서 사용하는 소프트웨어 경로**를 등록한다. 기본 `create_app()`은 이 등록을 만들지 않으며 실행 정책도 켜지 않는다. 실제 모델을 선정하거나 배포한 증거가 아니다. 현재 구현과 검사는 명시적 합성 fixture만 사용했다.

## 서로 다른 세 상태

| 상태 | 현재 코드가 확인하는 내용 | 현재 한계 |
| --- | --- | --- |
| 소프트웨어 운영 등록 | 실제 RT-DETR 어댑터·체크포인트·정책·소스·입력·Windows private Job 영수증·저장된 결과의 연결 | 서버 소유자의 명시적 등록과 별도 실행 승인이 필요하다. 성능 목표 통과를 의미하지 않는다. |
| 공개 벤치마크 자격 | 기존 고정 비교의 전체 DEV 배치와 정답을 다시 채점하고 개발 목표 상태를 보존한다. | 노출 DEV는 미사용 FINAL이 아니다. `public_benchmark_qualified`는 이 첫 구현에서 항상 false다. 실제 FINAL 추론 영수증과 정답 재채점 제공자는 아직 연결하지 않았다. |
| 공장 자격 | 공개 검증 제품군을 별도로 표시한다. | 회사 자료·공장 검증이 없으므로 `factory_qualified`는 항상 false다. |

개발 목표는 기존 `qualification.check_development_targets`의 **사진 단위 recall ≥95%, 정상 사진 FPR ≤2%**를 그대로 사용한다. 위치 검출·박스 정밀도와 실제 분모도 보존한다. 이미 사용한 DEV175, 공통 clean DEV157, 과거 TEST 또는 외부 진단 자료를 새 미사용 최종 시험으로 바꾸지 않는다. 등록 경로가 구현됐다고 목표 미달 모델을 최종 주력 모델로 선정하지 않는다.

선택적 `final_evidence`와 `exposure_audit`는 원래 FINAL 역할, 동일 모델·정책, 정확한 회원·제품군·분모, 물리적 식별 확인, byte/pixel 노출 기록, 보고서 지문과 목표 산술을 검사한다. 유효해도 `final_contract_recorded=true`라는 기록 진단만 만든다. 임의의 보고서 메타데이터를 실제 벤치마크 수행 증거로 승격하지 않는다. 보정 fit/validation 및 실제 보정 변환은 별도 연결이 필요하며 이 경로의 `confidence`는 내부적으로 `None`이다.

## 등록과 구체적 실행 경계

서버 소유자가 `OperationalReleaseManifest`를 파일로 보존하고 그 파일의 `FilePin`을 직접 전달한다. HTTP 요청으로 등록·모델 경로·실행 정책을 바꾸는 기능은 없다.

1. `ReleaseModel`의 단일 체크포인트와 runtime/policy/provenance JSON 구성요소를 핀으로 등록한다. 기존 비교와 같은 binding을 만들려면 비교 candidate의 `runtime`, `policy`, `provenance`를 각각 `JsonPart`로 사용한다.
2. 같은 candidate와 비교 보고서, 원본 등록 데이터 manifest, frozen RT-DETR adapter manifest를 지정한다. 비교 뷰는 명시적 `clean_native_policy` 또는 `clean_common_top5`이며 임계값을 검색하거나 조절하지 않는다.
3. 실제 `RtdetrAdapter`와 정확한 `CpuWorkerExecutor`를 구성한다. 이 첫 backend는 subclass나 임의 콜백을 허용하지 않는다. 취소 wrapper 또는 D-FINE GPU backend에는 각 실행 코드와 실제 정리 영수증을 포함한 별도 등록 구현이 필요하다.
4. 실제 adapter/worker/executor 소스와 Python 바이너리의 절대 경로·SHA, 고정 module 경로, 앱 소유 runtime 디렉터리, CPU4, 메모리·시간·출력 한도를 등록한다. 비교에 사용된 RT-DETR 소스 핀도 실제 소스와 일치해야 한다. 기존 worker는 package version 및 upstream source/checkpoint 검사를 그대로 수행한다.
5. `OperationalRelease(pin, adapter=adapter, dataset=dataset)`를 생성하고 동일 adapter 및 동일 ID/version의 기존 candidate `ModelRegistration`과 함께 `create_app(..., operational_release=release)`에 주입한다. 실행은 별도 `ExecutionPolicy`와 executor opt-in이 모두 허용해야 한다.

소스·모델·데이터 preflight는 모델을 import하거나 역직렬화하지 않고 파일을 읽는다. 실행 직전·결과 저장 직전에 등록과 모든 소스/모델 핀을 다시 확인하고, `load_development_dataset`으로 원본 역할·회원·라벨을 다시 감사한다. 기존 trusted 비교 scorer로 전체 DEV를 채점한 뒤 선언된 요약과 대조한다. 공개 데이터의 잠정 그룹 및 원래 검증 한계는 그대로 남는다.

실제 child 요청은 CPU, 해당 검사 사진의 정확한 경로·SHA·크기, 고정 adapter manifest만 허용한다. 캡처기는 직접 호출된 실제 executor의 새 UUID 영수증만 받는다. 요청·manifest·출력 바이트 핀, private Job 소유 필드, resume 전 Job 배정, breakaway 금지, 종료 코드, 정리 true, 남은 프로세스 0, payload 제거 후 `receipt.json`만 남은 디렉터리를 확인한다. 결과 저장 전에 같은 영수증을 다시 검증하고 raw 검출을 고정 정책으로 다시 투영하여 표시 박스를 대조한다. 원시 점수를 확률로 표시하지 않는다.

이것은 검토된 CPU worker의 수명과 결과 출처 증거다. Windows private Job을 네이티브 파일/네트워크 sandbox 또는 전체 site-package 바이트 attestation으로 표현하지 않는다. 생성된 임의 코드 실행 경계는 별도 OS 격리 제공자에서 다룬다.

## 중복·재시작·저장

앱의 단일 분석 lock과 SQLite `BEGIN IMMEDIATE`가 중복 실행을 제한한다. 실행 전에 pending attempt를 지속 기록한다. 어느 등록에서든 pending/blocked 실행이 남아 있으면 새 release ID도 다음 실행을 시작할 수 없다. 앱 재시작이나 같은 저장소 재연결은 상태를 초기화하지 않는다. 알려지지 않은 정리는 안전 보류로 남으며 HTTP 해제 기능은 없다. 서버 소유자는 실제 소유 자원·영수증을 확인한 뒤 별도 복구 절차를 마련해야 한다.

결과 저장 시 사진·모델·정책·소스 핀, 검사 revision, 실제 raw 출력과 영수증을 다시 확인한다. 검사 결과, 해당 revision의 원본 snapshot, release binding 및 실행 영수증 참조를 **한 SQLite transaction**에서 저장한다. 동시에 작업자 검토가 바뀌면 결과와 영수증이 함께 rollback된다. 실패 attempt와 알려진/불명확 정리 상태는 유지한다. 성공 이력 API에는 snapshot SHA와 연결된 `operational_release` 영수증을 덧붙인다. 이력을 읽을 때도 당시 등록 파일과 실제 보존된 영수증의 경로·SHA·소유 UUID를 확인하며, 사라지거나 변경된 증거를 기존 정리 true 값으로 대신하지 않는다.

## 작업자 화면과 범위

명시적으로 등록한 앱에만 다음 공개 검증 제품군이 추가된다.

- 한국어: **알루미늄 다이캐스팅 · 공개 데이터 검증**
- 베트남어: **Nhôm đúc áp lực · Kiểm chứng bằng dữ liệu công khai**

검사 화면과 보고서는 공개 표면 검증 범위 및 공장 검증 대기를 표시한다. 브래킷·하우징·커버·프레임은 이 범위를 상속하지 않는다. 선택한 제품군이 범위 밖이면 자동 분석 버튼을 비활성화하며 등록·작업자 검토·보고서는 유지한다. 기본 앱의 catalog와 후보 모델 경로는 그대로다.

## 검사

`tests/test_operational_release.py`는 실제 ML, 프로세스 또는 SSH를 실행하지 않는다. source/data preflight와 실제 executor 호출만 명시적 합성 fixture로 대체하고, 실제 RT-DETR 투영·입력 및 영수증 바이트 검증·API·SQLite 저장 경로를 검사한다. 핀 변경 전후, 다른 입력 경로, stale 영수증, 정리 실패, 제품군 미검증, 동일 revision 경합, 재시작 pending 보존과 등록 ID 우회를 포함한다. 유효한 합성 FINAL 선언조차 실제 benchmark/factory 자격이나 확률을 만들지 않는지도 확인한다.
