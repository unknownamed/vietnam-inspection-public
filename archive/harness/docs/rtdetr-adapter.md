# RT-DETR 기준 모델 연결

이 구현은 기존 B 프로젝트의 **RT-DETRv2 R18 / SoliDAIR final3600**과 별도로 선택된 검토 영역 정책을 통합하기 위한 연결부다. 최종 모델 선정이나 새 성능 검증 결과가 아니다. 현재 실제 실행 보류를 유지한다.

## 현재 검증 범위

- 명시적인 시험용 실행기를 사용한 어댑터 검사 33개 통과.
- 가중치·메타데이터·영역 정책·상위 소스 manifest·소스 archive 5개와 구현 참고 코드 5개, 상위 소스 124개 파일을 해시로 확인했다.
- 해시 확인에서 Torch, Torchvision과 모델 코드는 import하지 않았다.
- 실제 모델 import·가중치 로드·추론·성능 평가·학습·GPU·연구실 접속은 수행하지 않았다.

## 보존한 기준

`configs/models/rtdetr_r18_baseline.json`이 로컬 파일의 크기와 SHA-256을 고정한다. 큰 가중치는 복사하지 않는다. 소스 프로젝트의 코드·환경·중지 상태·원장은 변경하지 않는다.

| 항목 | 고정 구성 |
| --- | --- |
| 가중치 | `checkpoint-step003600.pt` / SHA-256 `2ac0e9de22d30e11227c3608a50473896522262f1063505ee439892b64ef8811` |
| 상위 구현 | RT-DETR commit `df2a96c8c3a098567a1149bf0248da6efe6d495d` |
| 입력 | 방향이 정규화된 RGB 사진, 각 변 512픽셀 이상, 최대 2천만 픽셀 |
| 전처리 | 원본에서 512×512 타일, 간격 410, RGB 값을 255로 나눔. 리사이즈·종횡비 변형 없음 |
| 원시 출력 | 타일별 query/class 조합 상위 100개, 점수 하한 0.005 |
| 결합 | 원본 정규화 XYXY 좌표, 클래스별 NMS IoU 0.5, 전체 상위 100개 |
| 검토 정책 | 사진 점수 ≥0.3202420175075531일 때 영역 점수 ≥0.14477089047431946, 클래스 구분 없는 NMS IoU 0.5, 표시 상한 5개 |
| 실행 | CPU, Torch 내부 스레드 4개, interop 1개. 프로세스 수명과 자원은 별도 소유 실행기가 제어 |

512픽셀 미만 입력은 이 기준 모델에서 거부한다. 임의 확대나 패딩을 추가하면 기존 동작이 달라지므로 별도 후보로 등록하고 검증해야 한다.

## 실제 의미와 제한

학습 클래스는 SoliDAIR의 넓은 표면·나사 관련 클래스 세 개다. 스크래치·찍힘·버 같은 회사 세부 결함 유형을 분류한 결과로 변환하지 않는다. 제품 계약에는 `defect_type="other"`인 검토 후보를 전달한다.

원시 점수와 사진별 gate는 내부 순위·선택에만 사용한다. 제품의 `confidence`는 결측 상태로 유지하며, 퍼센트·원인·조치·관찰된 외관 특징을 만들어 내지 않는다. 후보 부재도 작업자의 출하 정상 확정으로 바꾸지 않는다.

## 실행기 계약

`RtdetrAdapter(manifest, executor=...)`는 생성과 import에서 모델을 실행하지 않는다. 독립 소유 실행기를 명시적으로 전달해야 한다. 호출은 `executor(request: dict, manifest: dict) -> dict`이다.

요청에는 `schema_version`, 원본 `image_path`, `image_sha256`, `image_width`, `image_height`, `device="cpu"`만 포함한다. 정답·데이터 분할·제품군별 정답 정보는 전달하지 않는다.

worker는 `python -B -m mnc_harness.adapters.rtdetr_worker --request … --manifest … --output …` 형식으로 호출하도록 준비했다. 이 명령은 이번 단계에서 실행하지 않았다. `CUDA_VISIBLE_DEVICES=-1`과 bytecode 비활성화를 요구한다. 결과에는 요청 식별자와 원본 크기·해시·모델 버전, 정규화 XYXY `detections`, 타일 수가 들어간다. 원시 detection은 `bbox`, `score`, `model_class`만 허용한다.

`predict()`는 내부 평가 연결을 위한 원시 `image_score`, `image_defective`, 표시 `findings`, 표시 전 `raw_regions`를 반환한다. `analyze()`는 제품 계약으로 변환하면서 원시 점수와 세부 source class를 화면의 신뢰도로 전달하지 않는다. 작업자 최종 판정은 별도로 유지한다.

## 원본 보호와 의존성

worker는 검증한 상위 소스 124개 파일만 통합 프로젝트의 새 실행 디렉터리에 복사한다. 이 복사본으로 정상 `src` import를 사용하므로 원본의 기존 bytecode를 실행하거나 새 bytecode를 기록하지 않는다. 복사본에는 상위 LICENSE도 포함한다. 원본 `mc_inspection` 모듈이나 원본 가상환경은 실행하지 않는다.

모델 생성은 `pretrained=False`로 고정한다. 네트워크 audit guard를 설치하고, 등록한 로컬 가중치를 `torch.load(map_location="cpu", weights_only=True)`로 읽은 뒤 FrozenBN 전환 후 strict state 로드를 수행하도록 작성했다. 원본 디렉터리의 쓰기·이름 변경·삭제도 audit guard에서 차단한다. 실패 시 원본 경로나 traceback을 stdout/stderr로 출력하지 않는다.

실행 환경의 패키지 이름·버전 25개는 manifest의 `runtime.package_versions`에 기록했다. 핵심 버전은 Torch 2.9.1, Torchvision 0.24.1이다. CPU wheel과 기존 CUDA wheel의 빌드 접미사는 비교에서 분리하되, worker의 사용 장치는 항상 CPU로 제한한다. 새 환경에서 실제 import와 추론이 통과했다는 뜻은 아니다. 의존성 설치 메타데이터 검사와 실제 실행 검증을 구분한다.

상위 RT-DETR 소스는 Apache-2.0, 학습 자료는 원본 기록상 SoliDAIR CC-BY-SA-4.0이다. 이 정보는 파일 출처 보존용이며 회사 현장 배포·가중치 재배포 허가를 새로 확정한 기록이 아니다. 데이터와 가중치는 자동 배포에 포함하지 않는다.
