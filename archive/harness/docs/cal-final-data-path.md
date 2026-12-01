# 별도 CAL·FINAL 데이터 경로

2026-10-16 기준 **지금 미사용 CAL·FINAL로 등록할 수 있는 자료는 확인되지 않았다.** 기존 개발 목표인 불량 사진 recall ≥95%, 정상 사진 FPR ≤2%는 그대로 유지한다. 노출된 DEV에서 이를 넘겨도 미사용 시험·확률 보정·M&C 현장 자격을 만들지 않는다. 이 조사는 원본 프로젝트를 읽기만 했으며 대용량 데이터 다운로드·모델 실행·연구실 접속을 하지 않았다.

기계가 읽을 계획은 `references/cal-final-data-plan-2026-10-16.json`, 이번에 조회한 작은 원저자 메타데이터의 실제 본문과 SHA는 `references/cal-final-primary-metadata-2026-10-16.json`이다. 둘 모두 계획·조사 자료이고 새 데이터 등록이나 평가 결과가 아니다.

## 기존 자료를 유지할 역할

| 자료 | 확인한 상태 | 새 CAL·FINAL 판단 |
|---|---|---|
| SoliDAIR TRAIN542 / DEV175 / 공통157 | 학습·모델/임계값 선택·반복 평가에 노출. 현재 manifest의 실물 독립성은 false | 기존 역할 유지 |
| SoliDAIR 역사적 TEST739 | 보호된 과거 시험. 이번에 사진·정답을 열지 않음 | 새 미사용 FINAL로 이름을 바꾸지 않음 |
| KolektorSDD 64장 / 금속 표면 84장 | `3개 평가`의 실제 공개 비교·진단 결과가 존재 | 기존 노출 진단 유지 |
| VisA·AutoVI·CR7·PCB 및 다른 원본 qualification | 원본의 학습·보정·qualification 사용을 보존. VisA/AutoVI exposure 파일에 과거 노출 명시 | 새 미사용 시험으로 승격하지 않음 |
| RobustAD MetalParts | 원본 1,402사진·502마스크 확보·기존 외부 평가 준비. 실물 ID와 최신 전체 실행 노출 이력은 미확인 | 독립 FINAL 불가 |

현재 SoliDAIR 분할은 제공자의 공식 분할이 아니라 과거 사용자가 승인한 보수적 파일명 그룹 분할이다. 파일/픽셀 SHA가 겹치지 않는 것과 서로 다른 실물·촬영 세션이라는 사실을 구분한다. 원본의 오래된 `model_called=false`나 '미노출' 문구 하나로 이후 사용 이력을 초기화하지 않는다.

## 조건부 우선 후보: M2AD Motor

[원저자 데이터 카드](https://huggingface.co/datasets/ChengYuQi99/M2AD)는 Apache-2.0을 선언한다. [원 논문](https://arxiv.org/html/2505.10996v1)의 Table 5는 Motor를 금속 Front/Back으로 설명하며, 인공적으로 만든 결함과 한 실물당 12시점×10조명을 제공한다. 이는 실제 사진을 이용한 공개 촬영 조건 연구 자료다. 알루미늄 합금·HPDC 공정·M&C 제품과의 동등성은 확인되지 않았다. 공개 논문의 성능 표를 이 프로젝트 모델의 최종 결과로 쓰지 않는다.

공식 revision `05abc5d03167354a7ef98541236b5c0bd00abadf`의 `jsons.zip`은 1,100,022바이트이며, 기존 로컬 사본의 SHA `bbeaa75c231c981e443c818859a701fcc0daf1769065abd91631f7e676725980`가 이번 원저자 LFS 메타데이터와 일치했다. 사진을 열지 않고 메타데이터만 재계산했다.

| 공식 Motor 역할 | 사진 수 | 정상 object_name 후보 | 불량 object_name 후보 |
|---|---:|---:|---:|
| TRAIN | 3,600 | 30 | 0 |
| TEST | 8,400 | 20 | 50 |

각 object_name에는 120사진이 연결된다. [제공자의 고정 분할 생성 코드](https://raw.githubusercontent.com/hustCYQ/M2AD/a606aa0e1614f23dad70da26430dd66095192141/data/gen_metadata/m2ad.py)는 정상 실물 이름을 seed42로 섞어 60%를 TRAIN에 넣고 나머지 정상과 모든 NG를 TEST에 둔다. 원래 `object_anomaly`, `image_anomaly`, `detectable`, `mask_path`, `seg_path`, 시점·조명·원 분할을 모두 보존한다.

이 후보도 아직 미사용 FINAL이 아니다. 과거 원본 조사에서 **Motor/Good/008과 Motor/NG/hole_2_013의 사진 8장과 마스크 4개가 관찰됐다.** 두 그룹의 모든 시점·조명·가능한 연결 실물을 통째로 격리해야 한다. 또한 TRAIN/TEST의 전체 object_name 교집합은 0이지만 끝 세 자리 번호의 교집합은 30이다. 이 번호가 정상/결함 전후의 같은 실물을 뜻하는지, 별도 번호 공간인지는 현재 근거로 확정할 수 없다. 번호 일치는 **가능한 연결을 보수적으로 격리하는 단서**이고 동일 실물의 증명도, 서로 다른 실물의 증명도 아니다. 실제 물리 매핑이 확인되기 전 `physical_identity_verified=false`를 유지한다.

Motor TEST의 원 이미지 라벨은 정상 2,400·불량 6,000이다. 그중 `detectable=false`인 불량 이미지 107장도 현재 제안한 전체 촬영 조건 코호트에 남긴다. 결과를 본 뒤 가시성이 낮은 실패 사진을 빼지 않는다. 원저자의 Invariant 필터를 별도 사용하려면 그 회원을 먼저 고정하고 다른 결과로 보고해야 한다. semantic mask를 실제 결함 instance 박스 정답으로 과장하지 않는다.

다운로드 후보는 [고정 Motor.zip](https://huggingface.co/datasets/ChengYuQi99/M2AD/resolve/05abc5d03167354a7ef98541236b5c0bd00abadf/Motor.zip), 14,955,220,087바이트, 원저자 LFS SHA `eeffdb29450b5ffc5cb9bbc85afa5010ee633eefb87c4515c0f20b74f93e3e0f`다. **이번에는 다운로드하지 않았다.** Apache 선언은 이용조건 검토의 근거이며 회사 배포물 전체의 권리·모델 유래 권리·현장 자격을 자동 승인하지 않는다. 실제 배포 전에 [Apache 2.0 원문](https://www.apache.org/licenses/LICENSE-2.0)의 라이선스/NOTICE/귀속·변경 고지와 해당 데이터 권리 범위를 보존한다.

## 대안과 제외 이유

| 후보 | 공식 분할·원 라벨·실물 근거 | 이용 조건 및 판단 |
|---|---|---|
| M2AD Holder | 금속 Golden/Pink. 공식 TRAIN 3,600 / TEST 8,280. TEST에는 불량 실물의 이미지 라벨0인 시점 1,110장이 있어 `image_anomaly=0`을 정상 부품으로 바꿀 수 없음 | 같은 카드 Apache-2.0. 원 라벨/가시성 매핑과 실물 연결이 미확인이라 후순위 |
| RobustAD MetalParts | [제공자](https://huggingface.co/datasets/AmazonScience/RobustAD)의 TRAIN 및 test0–test6. 반사성 금속 부품·binary/semantic mask. 같은 부품의 촬영 변화와 기존 사용 감사 필요 | CC BY4.0 선언. [CC 원문](https://creativecommons.org/licenses/by/4.0/)의 귀속·변경 조건을 보존해도 독립 실물 증거가 생기지 않음. 기존 코호트의 역할 유지 |
| Real-IAD end_cap/mounts/u_block | [공식 페이지](https://realiad4ad.github.io/Real-IAD/)는 원 분할 JSON과 다중 시점을 제공. [원저자 카드](https://huggingface.co/datasets/Real-IAD/Real-IAD)의 sample key로 같은 실물 5뷰를 묶을 수 있으나 실제 회원·정상 대조군·중복 감사 전 | CC BY-NC-SA4.0 및 연구 목적 제한. 접근은 연락처 공유 조건 동의가 필요하며 이번에 로그인·신청하지 않음. 회사 상용 용도로 승인된 자료 아님 |
| MVTec AD2 | [제공자](https://www.mvtec.com/research-teaching/datasets/mvtec-ad-2)의 정상만 있는 TRAIN/VALIDATION, 정상·불량 공개 TEST와 비공개 GT TEST. 비공개 평가는 제공자 서버만 가능 | CC BY-NC-SA4.0, 상업 목적 금지 명시. 정상만으로 두 클래스 확률 보정을 fitting할 수 없음. 이번 서버 제출·양식 동의 없음 |
| KolektorSDD2 | [제공자](https://www.vicos.si/resources/kolektorsdd2/): TRAIN 246불량+2,085정상, TEST 110불량+894정상. 원본 프로젝트에서 이미 확보·학습/평가 기록 | CC BY-NC-SA4.0, 상업 이용 별도 문의 명시. 과거 TEST 노출 유지 |

비상업 제한 자료의 연구 이용과 회사 상용 개발·배포는 같은 허가가 아니다. 공개 웹사이트 템플릿의 라이선스를 데이터 라이선스로 대신하지 않는다. 이 단계에서 권리 동의나 연락을 대행하지 않았다.

## 실행 전에 고정할 CAL·FINAL 계약

1. 원저자 revision·아카이브/메타데이터/라이선스 SHA와 원 분할을 고정한다. 현재 TRAIN/DEV/보정/시험 이력은 모든 원본 원장과 source byte·복호 픽셀 SHA로 이어받는다. 알려진 노출 실물 및 연결된 다른 촬영 전체를 격리한다. 과거 시험을 새 FINAL로 세탁하지 않는다.
2. 검증된 physical ID와 촬영 세션·batch·정상/결함 전후 연결, 동일 byte/pixel 및 검토한 근접 중복의 연결 성분을 만든다. 모든 시점·조명을 하나로 묶는다. 연결 미확인은 독립성 미확인으로 남긴다. 사진 수를 독립 실물 수로 세지 않는다.
3. 적격 성분만 대상으로 원 source category/라벨 층 안에서 `SHA256(revision + NUL + component_id + NUL + "mnc-cal-final-public-protocol-v1-20261016")` 순으로 정렬한다. 앞 `floor(N/5)`는 CAL_fit, 다음 `floor(N/5)`는 CAL_validation, 나머지는 FINAL로 **모델 실행 전에** 고정한다. 혼합 라벨 성분도 쪼개지 않는다. 지금 회원과 수는 미정이며 단 한 장도 새 역할로 등록하지 않았다.
4. CAL_fit은 동결한 모델·추론 정책의 사전 선언 보정 변환만 fitting한다. CAL_validation은 다른 성분에서 변환을 확인하며 임계값·checkpoint·전처리를 고르지 않는다. 이를 바꾸면 노출 이력을 추가하고 새 validation이 필요하다. FINAL은 모든 선택이 끝난 단일 고정 모델·정책·보정의 한 번 평가다. 보고 개선을 계속하면 `test_used_for_tuning`을 남긴다.
5. 결과는 모델/runtime/정책/학습 회원·보정·코드·split SHA와 실제 완주·정리 영수증을 묶는다. 모든 분모·실패·NoDetection을 보존한다. 기존 recall/FPR와 위치 지표를 그대로 사용하며 임의 새 위치 gate나 유리한 부분집합을 만들지 않는다. 실제 생산 유병률이 다른 공개 인공 결함의 보정값은 M&C 불량 확률이 아니다. 회사용 confidence는 계속 결측이다.

구현상 `qualification.RoleEvidence.original_role`은 현재 TRAIN/DEV/calibration_validation/final_test만 받으며 `release_diagnostics`는 원 역할과 역할이 같아야 한다. 제공자 TEST를 이 필드에 임의로 CAL·FINAL로 써넣으면 안 된다. 향후 등록기는 **원저자 분할**과 **하네스 최초 등록 역할**·노출 이력을 각각 보존하는 검토된 provenance 연결이 필요하다. 이번 조사에서 이 검사나 기준을 수정하지 않았다.

후속 취득은 별도 독립 캐시에 정확한 Motor.zip만 받고 전체 원저자 SHA를 검증한 다음, 경로 탈출·링크·별칭·대소문자 충돌·과대 압축 해제를 막는 방식으로 원본을 보존한다. 신뢰된 데이터 관리 작업만 이미지/마스크 전체 SHA·픽셀 SHA·원 라벨을 검사한다. FINAL 입력·정답은 개발 worker에 주지 않는다. 소량 metadata 취득의 성공을 실제 15GB 확보나 실물 독립성의 증거로 바꾸지 않는다.

M&C 실제 자격에는 별도의 대표 제품·공정·조명·카메라·생산 batch와 실물 ID, 권한 있는 품질 판정이 붙은 새 촬영이 필요하다. CAL_fit/validation/FINAL을 촬영·생산 단위로 분리하고, 검증한 제품 조합만 명시한다. 현재 회사 자료의 수·권한·생산 비율은 알 수 없으며 회사 전체 제품군 지원이나 현장 검증 완료를 주장하지 않는다.
