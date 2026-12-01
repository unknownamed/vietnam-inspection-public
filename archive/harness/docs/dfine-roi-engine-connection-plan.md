# D-FINE 수동 ROI 실행 연결 계획

상태: 소스 연결 계획만 보존한다. 실제 ROI 실행·검증·모델 등록은 `null`이다. 기존 고정 DEV, 프런트엔드, 학습 소스는 수정하지 않는다. 아래 경계는 최종 학습 체크포인트와 동일 체크포인트의 고정 DEV 근거가 준비된 뒤 별도 소스 검토·실행 자격 검증을 거쳐 구현할 대상이다.

## 재사용할 경로

| 경로·함수 | 재사용 범위 |
| --- | --- |
| `mnc_harness/roi_inspection_provider.py::prepare_roi_crops` | 원본 인코딩 SHA와 RGB 픽셀 SHA를 검증하고, 저장된 native ROI의 불변 PNG 바이트 튜플만 엔진에 전달한다. 전체 사진 경로를 모델 엔진에 넘기지 않는다. |
| 같은 파일 `OwnedROICropEngine`, `RegisteredROICropAdapter`, `project_execution` | 실제 소유 실행·정리 증거 검증, crop 픽셀 재대조, 원본 좌표 투영을 연결한다. 모든 저장 ROI를 정확히 한 번 처리한다. |
| `mnc_harness/roi_inspection_api.py::create_app` | 기존 Store·사진 revision·ROI version 원자적 반영, 작업자 검토, 한국어·베트남어 화면과 보고서를 그대로 사용한다. |
| `mnc_harness/adapters/dfine_worker_v5.py::predict` | 고정 A5의 FP32 모델·1024 tile/stride512·패딩 제거·`restore_box`·native global NMS100 수학을 보존한다. |
| `mnc_harness/dfine_training.py::fixed_tiles`, `restore_box`, `global_nms` | crop 내부 추론과 원래 crop 좌표 복원을 재사용한다. |
| `mnc_harness/dfine_windows_training_io.py::Publication`, `TorchLoadProxy` | 등록된 체크포인트 메타데이터·실제 payload, 소유 FD, CPU `weights_only=True`, 빈 safe globals 검증을 재사용한다. |
| 검토된 Windows `protected_stage`·parent sampler·CONTROL publisher | own Job/SID/start/all-member 검증, GPU 정리 후 별도 CPU 전체 ENV·소스·입력·payload 감사, 동일 실행 mutex와 원래 controller lock을 유지한다. |

## 좁게 새로 필요한 경계

1. **stdlib ROI 계약·등록·영수증 검증자.** 기존 `dfine_training.validate_inference_request`는 `DEV_INPUTS_ONLY` 역할만 허용한다. 별도 `OPERATOR_ROI_CROP_INPUTS_ONLY` 검증자를 명시적으로 연결하며, 운영 사진을 DEV로 부르지 않는다. 원래 per-sample 바이트·픽셀·크기 스키마를 유지하고 crop 파일만 입력한다. GPU 자식이 API/Pydantic을 미리 import하지 않도록 분리한다.
2. **고정 lazy Windows GPU/CPU ROI worker.** 검증된 A5 raw source를 compile하고 `predict.__code__`를 보존한다. 바뀌는 연결은 역할 검증자와 검토된 파일·runtime·FD 로더뿐이다. 모델·RNG·정밀도 수학은 변경하지 않는다.
3. **구체 `OwnedROICropEngine`과 보호 parent.** 원본 요청·ROI·crop 인코딩/픽셀·모델/카탈로그/정책·runtime·source·actual native 영수증을 묶는다. 등록 시 전체 자격을 한 번 검증해 불변 bundle snapshot을 보존하고, 요청/준비상태 확인마다 DEV175 재채점이나 전체674 이미지 재해시는 하지 않는다. 각 실행의 critical bytes와 fresh owned runtime/정리 증거는 실제로 확인한다.
4. **옵트인 제품 entrypoint.** `RegisteredROICropAdapter(engine, Store(data_dir).image_path)`를 기존 `create_app(data_dir, backend=...)`에 주입한다. HTTP가 임의 callback·모델 경로·실행 명령을 선택하지 못한다. 기존 화면을 복제하지 않는다.

예정 파일 이름은 `dfine_roi_contract.py`, `adapters/dfine_roi_worker.py`, `dfine_roi_engine.py`, `tools/run-dfine-roi-operator.py`다. 현재 어느 파일도 이 계획으로 생성·등록하지 않는다.

## 좌표·정책·표현

A5 결과는 패딩된 tile 좌표가 아니라 **원래 입력 crop의 정규화 xyxy**다. 좌표에 crop의 실제 너비·높이를 곱해 crop 픽셀 xyxy로 만들고, 공통 provider에는 실제 ROI 너비·높이를 `input_width/height`로 전달한다. 그러면 기존 `crop_box_to_native`가 native ROI 위치를 더한다. 내부 1024 패딩은 A5 `restore_box`에서 이미 제거되므로 제품 투영에서 다시 보정하지 않는다.

기존 공학 DEV 정책은 `runtime/dfine-development/dev175-v1/inference-policy.json`, SHA256 `0c7146f6d1a57df498e6d0037deb179f884efcceccb29cac847879f997251f66`이다. score floor .005, NMS IoU .5, native100, **최대 score ≥ .3일 때만 image gate를 열고 region score ≥ .1을 선택**한다. `dfine_evaluation.predictions_from_dfine_result`가 이 순서를 검증한다. ROI별 적용은 새 역할·새 정책 SHA로 기록하며 보정 확률이나 검증된 ROI 성능이라고 부르지 않는다. native100과 DEV common5 비교는 구분한다.

공통 예측은 `OPERATOR_ROI_CROP_PREDICTIONS` 역할, 원요청 SHA, 정확한 `roi_id/region/crop_pixel_sha256`, crop native 크기, `affine_resize_without_padding_clip_to_ROI_v1`, 픽셀 xyxy 검출로 구성한다. 클래스0은 `surface_defect_suspected`만 허용하며 subtype을 추정하지 않는다. 원점수는 실행 증거에 보존하되 제품 confidence는 `None`이다. 현재 공통 제한인 32 ROI·합계20M pixels·최대200 findings를 초과하면 명시적 hold로 처리하고 조용히 버리거나 새 NMS를 추가하지 않는다. 미검출은 작업자 확인 정상 판정을 만들지 않는다.

## 실행 자격과 남은 연결

실제 완료 TRAIN2520/39920/cursor40,0, 최종 payload·immutable generation 메타데이터와 전체 CPU 감사, **동일 payload의 전체175/clean157** 평가 근거가 먼저 필요하다. 650/700 진행 체크포인트나 CPU migration만으로 완료 모델·성능 자격을 만들지 않는다. 실제 최종 학습 증거가 새 V7 계열이면 현재 DEVv2의 V4 activation 의존성도 별도 버전으로 정직하게 연결해야 한다. 기존 DEVv2에 새 증거를 V4라고 끼워 넣지 않는다.

초기 제품 연결은 실제 검증된 범위의 `development_review`로 제한할 수 있다. 95% recall/2% FPR은 유지할 내부 개발 목표이며, 목표 미달을 운영 배포 통과로 바꾸지 않는다. 공장·제품군·ROI 정확도는 별도 근거 전까지 미검증이다. 회사의 빨간 관심영역은 결함 GT가 아니다. 고정 DEV175/clean157·GT·노출 이력·scorer를 변경하지 않는다. 실제 ROI 실행 결과를 Store에 반영하기 전에 native 소유·정리와 원요청의 revision·ROI·픽셀·모델·정책 전체 일치를 확인한다. Linux 실행 증거 형식을 꾸며 넣지 않는다.

이 계획에는 실제 추론·GPU·SSH·체크포인트 재해시·등록·Store 쓰기가 없다. 소스 근거와 현재 `null` 자격은 `qa-output/dfine-roi-engine-connection-plan.json`에 보존한다.
