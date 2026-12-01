로컬 고정 모델 운영 연결
=======================

새 `tools/run-local-model-operator.py`는 기존 한국어·베트남어 운영 화면을
`local_operator_api.create_app`에 연결한다. 기존 manual API, RT-DETR release,
현재 실행 중인 PatchCore 학습·평가 소스는 바꾸지 않는다. 기본 명령은 도움말만
표시한다. 사용자 실제 실행 승인은 이미 있으며, root가 새 프로필의 소스 검토와
등록·실행 자격을 확인한 뒤 실행한다. 에이전트는 모델·GPU·SSH를 실행하지 않았다.

구체 실행 경로는 `LocalModelProvider` → `LocalOperatorJournal` →
`LocalPatchcorePhotoExecutor` → `patchcore-local-operator-worker.py`다.
서버가 등록한 모델·bank·policy만 사용하며 HTTP가 경로·스크립트·GPU·가중치나
정책을 선택할 수 없다. 현재 운영 등록은 없으며 기본적으로 분석은423으로 닫힌다.

운영 진입 조건은 같은512 후보의 실제 전체175장·clean157 native100 결과가
각각 recall≥95%, 정상 FPR≤2%를 만족하는 것이다. 원 parent의 실제 Job 정리,
전체25 raw batch, bank·sampling·normal spool·threshold와 원 GT 계약을 원래
고정 scorer로 재검증한다. 새 pure scorer는 동결 함수의 산술 prefix와 최종
반환식을 그대로 사용하고 파일 출판 부분만 제외한다. 기존 proof를 다시 쓰지
않는다. 임의 boolean·숫자·일부 결과만으로 운영을 열 수 없다. common5는
추가 비교이며 운영 표시 cap을5로 바꾸지 않는다. 위치 성능에 임의 합격선을
추가하지 않는다. 이미 노출된 DEV여서 공장·미사용 최종 시험·확률 자격은 아니다.

전체 검증은 실행기 등록 시 한 번 수행하고, immutable `QualificationSnapshot`에
등록·모델·정책·원 보고서·scoring proof·소스 핀과 retained artifact stat identities를
묶는다. 반복 화면 조회는 bounded control pins와 소스 및 stat identities만 확인하며
175장 재채점이나674 원사진 해시를 반복하지 않는다. 변경 시 cache를 폐기하고
재검증한다. 매 실제 분석은 bank·backbone·threshold·그 사진 및 runtime 전체의
바이트를 별도로 새로 검증한다. 이 cache는 같은 계정의 악의적 코드에 대한 OS
쓰기 sandbox라는 주장이 아니다.

새 worker는 OPERATOR_INPUTS_ONLY 역할의 사진1장만 받는다. 현재 검증 입력
범위와 같은2448×2048 RGB canonical PNG이며 원 encoded byte SHA, `RGB:WxH:`
header를 포함한 pixel SHA, 원 Store UUID·사진 ID·revision·snapshot·catalog·
등록·model bundle·policy SHA와 고유 nonce를 묶는다. 사진을 DEV로 바꾸거나
정답·defect subtype을 넣지 않는다. frozen TiledFeatures/MatrixBank/image_raw로
63개의512 tile 전체를 계산하고 원래 cell8 좌표로 합친다. 원시 squared-L2는
1을 넘을 수 있고 확률·minmax 값으로 바꾸지 않는다. native100 projection만
기존 AnalysisOutput의 generic `other` 의심 영역으로 내보낸다. 실제 출처 라벨은
surface_defect 하나이며 scratch/burr/crack을 추정하지 않는다. confidence는 None.

같은 로컬 GPU mutex를 전체 실행·정리 동안 유지하므로 로컬 bank/feature 작업과
겹치지 않는다. private Windows Job을 생성 시 할당하고 suspend→소유 검증→
CPU4/BELOW_NORMAL→resume을 유지한다. Job RAM4GiB, allocator.30,
GPU free6GiB 입장/4GiB 유지, host RAM8/4GiB, disk24/16GiB,
300초 상한이다. 기존 WDDM baseline은 그대로 두고 새 외부 client나 자원 불명 시
우리 Job을 중단한다. 모든 관측 native 자식 PID+시작 identity를 보존하고
성공·실패·중단 모두 Job 잔여0과 그 전체 PID의 실제 GPU 부재를 확인한다.
17158 runtime 파일의 전체 바이트를 -I -S -B child에서 ML import 전과 계산 후
검증한다. 원 환경·다른 프로세스는 변경하지 않는다.

Store는 분석 요청·실행기 원 receipt·결과·image/policy/catalog 모델 identity를
revision 변경 및 history와 같은 SQL transaction으로 기록한다. 수정된 사진,
revision 경합, schema·policy·runtime 실패나 정리 불명에서는 결과를 저장하지
않는다. 정리가 불명확한 작업은 다음 분석도 막는다. 빈 영역은 `analyzed/pending`
이며 작업자 확정 OK가 아니다. 보고서도 작업자 검토 대기와 공개 검증 범위를
보존하고 미산출 신뢰도를 숨긴다.

등록 문서는 schema_version1/backend `reviewed_local_patchcore_native512_one_photo_v1`,
public_report FilePin, 아래6 소스 FilePin tuple, model_id, model_version
(원 model bundle SHA), inference_policy_sha256을 가진다. 생성은 trusted
서버 설정에서 `registration_dict(LocalPatchcoreRegistration(...))`로만 한다.
소스는 local_patchcore_operator.py/local_operator_wire.py/local_operator_provider.py/
local_operator_api.py/adapters/patchcore_operator.py 및 고정 worker다.
현재 후보의 실제95/2 미충족이면 등록을 출판하지 않는다.

```powershell
.venv/Scripts/python.exe -B tools/run-local-model-operator.py
.venv/Scripts/python.exe -B tools/run-local-model-operator.py --serve --registration <검토된절대경로> --registration-sha256 <정확한SHA>
```

별도 연구 cache export는 운영95/2와 다른 역할이다. 실제 완료·정리·원 bank/DEV
무결성을 검증한 모델을 연구에 쓰더라도 운영 모델 자격으로 바꾸지 않는다.

순수 검사: `tests/test_local_operator_provider.py` 35개, 모델/실제 프로세스/
GPU/네트워크 없이 통과했다. 실제 launch 경계는 explicit fake native Job으로
source/request/manifest/one-photo staging을 검사했다. 실제 새 worker의 CUDA
호환성과 arbitrary photo 추론은 root의 별도 실제 검증 전이다.
