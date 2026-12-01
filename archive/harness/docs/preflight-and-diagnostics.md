# 모델 연결·사전 점검·진단 작업

현재 범위는 연결 코드·독립 환경 설치와 명시적인 시험용 입력 검증이다. 실제 모델 실행 보류를 유지한다. 환경 설치 완료와 실제 모델 호출 검증을 구분한다.

## 연결 범위

`integration.create_baseline_app()`은 RT-DETR 기준 후보를 제품 API에 연결한다. 기본 추론·연구 실행은 비활성이다. config에는 후보의 이름·버전·`role=candidate`만 등록하며 최종 선정·제품 성능·보정 확률을 선언하지 않는다. `/analyze`는 보류 상태에서 423을 반환한다. HTTP 요청으로 보류를 해제할 수 없다.

추후 허가된 서버 코드가 `ExecutionPolicy(inference_enabled=True)`를 명시해야 실행기가 동작한다. 기본 모델 Python은 `runtime/environments/rtdetr-cpu/Scripts/python.exe`다. 별도 인터프리터는 서버 생성자 `model_python`으로만 지정한다. 설치는 완료했지만 실제 호환 검증은 아직 필요하다. 이 factory는 현재 로컬 소스 checkout과 절대 경로 manifest를 사용한다. 배포용 패키지와 이동 가능한 자산 구성은 후속 작업이다.

## 실행 전 점검

다음 명령은 해시·크기·입력 규격과 설치 패키지 메타데이터만 확인한다. Torch import, 가중치 역직렬화, worker 생성, 추론, 평가 지표 계산은 하지 않는다.

```powershell
.\runtime\environments\rtdetr-cpu\Scripts\python.exe -I -m mnc_harness.preflight `
  --model configs/models/rtdetr_r18_baseline.json `
  --dataset configs/evaluation/metal_surface_diagnostic.json `
  --output qa-output/baseline-preflight-model-env.json
```

2026-10-15 읽기 전용 점검 결과:

| 항목 | 확인 결과 |
| --- | --- |
| 모델·정책·소스 | 등록한 134개 파일 해시 일치 |
| 공개 진단 자료 | 84장, 불량 19장, 정상 65장, 14그룹, 결함 69개 |
| 사진 무결성과 규격 | 84장 해시·크기 확인, 모두 native512 규격 지원, 각 6타일 |
| 현재 Python | 모델 전용 `runtime/environments/rtdetr-cpu`, Python 3.12.14 |
| 추론 의존성 | 고정 25개 일치, 제품 의존성을 합한 39개 잠금 휠 설치·출처·해시 확인 |
| 실제 모델 성능 | 미산출 |

모델 전용 환경의 결과는 `compatibility=ready_for_authorized_execution`, 차단 사유는 없다. 개발용 `.venv`에서 남긴 이전 차단 기록은 보존한다. 차단이 있으면 명령의 종료 코드는 2다. 차단이 없어도 패키지 메타데이터와 입력 규격이 맞는다는 뜻이다. 실제 import·추론 호환성과 성능을 보증하지 않는다. 이 도구에는 실행을 시작하는 옵션이 없다.

## 진단 계획과 실행 경계

`diagnostics.prepare_diagnostic(dataset_manifest, model_manifest)`는 읽기 전용 계획을 만든다. 파일을 생성하거나 모델을 호출하지 않는다. 입력 manifest, 모델 버전, 샘플·정답 해시, IoU와 매칭 정의, 어댑터·평가기·worker·실행기 코드의 해시를 연결한 `job_fingerprint`를 반환한다.

`DiagnosticRunner(root)`는 기본 실행 비활성이다. 추후 허가된 코드가 별도로 실행을 활성화하고 소유 실행기를 쓰는 후보를 전달해야 한다. 현재 기준 RT-DETR manifest와 공통 진단 계약을 연결하며, 다른 후보는 추가 어댑터·manifest 검증을 구현해야 한다.

- 작업마다 고정 지문의 전용 폴더를 독점 생성한다. 성공·실패·중단한 작업을 같은 구성으로 자동 재실행하거나 덮어쓰지 않는다.
- 모델에는 사진 경로와 크기만 전달한다. 정답, GT 클래스, 실물 그룹은 평가기에 남긴다.
- 사진 gate는 사진 판정으로, 실제 표시 박스는 위치 평가로 사용한다. raw score는 내부 기록이며 실제 확률이 아니다.
- 첫 엔진 오류에서 중단한다. 오류 코드·가능한 소유 실행 영수증 지문과 미처리 ID를 남기며 전체 표본 분모를 유지한다.
- 누락·실패, 데이터·모델 설정·구현 변경, 저장 실패가 있으면 성공 성능을 발행하지 않는다. 중단 신호는 기록 후 다시 전달한다.
- 실제 경과시간을 기록한다. 발표 편집이나 목표 시간에 맞춰 수치를 바꾸지 않는다.

공개 진단 점수만으로 운영 모델을 채택하지 않는다. 독립 최종 시험, 유형·제품군 검증, 확률 보정은 별도 계약이 필요하다. 진단 기록은 자율 AI 계획·수정·학습 루프에 아직 연결하지 않았다. 강제 종료 후 남은 작업의 자동 재개도 하지 않으며 소유·정리·비용 증거를 확인하는 복구 절차가 후속 범위다.

## 검사 범위

API는 명시적 시험용 어댑터, 평가기는 합성 정답·예측, CPU 실행기는 표준 라이브러리 시험 worker만 사용한다. 실제 모델 import·로드·추론·평가, GPU, 연구실 접속은 수행하지 않았다. 프론트 기본 업무 흐름은 서버 없는 브라우저/API 검사로 확인했다.
