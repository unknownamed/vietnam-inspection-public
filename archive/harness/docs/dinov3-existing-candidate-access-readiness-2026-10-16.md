# 기존 DINOv3 두 후보의 접근·소스 준비 상태

2026-10-16 공개 1차 자료와 인증 없는 공식 JSON metadata만 읽었다. 가중치·소스 archive 다운로드, 로그인·토큰 조회·약관 동의·모델 실행은 하지 않았다. 기존 후보·분할·장부·목표는 그대로다.

공식 `facebookresearch/dinov3`의 조회 당시 main은 **`6876159a11b4df116f30f667f8c9888617df0751`**(2026-07-15)이다. 실행 등록은 여전히 없으며 이 commit의 코드·의존성 전체 해시를 취득·검토해야 한다. [공식 commit](https://github.com/facebookresearch/dinov3/commit/6876159a11b4df116f30f667f8c9888617df0751), [공식 commit API](https://api.github.com/repos/facebookresearch/dinov3/commits/main).

| 기존 후보 | 공식 HF revision | 공개 metadata의 가중치 | 접근 상태 |
|---|---|---|---|
| `dinov3-7b-lvd-boxhead-v1` | `b80367753773648a6793235ab9c65cdbb029506f` | F32 6,716,035,072 parameters; safetensors 6조각, 합계 26,864,210,088B | public repository, **manual gate** |
| `dinov3-l-lvd-same-boxhead-control-v1` | `ea8dc2863c51be0a264bab82070e3e8836b02d51` | F32 303,129,600 parameters; `model.safetensors` 1,212,559,808B | public repository, **manual gate** |

이는 원격 metadata의 선언값이다. 실제 파일을 받거나 SHA를 재검증하지 않았다. 공개 API가 제공한 각 LFS SHA는 [작은 QA](../qa-output/dinov3-existing-candidate-access-readiness-2026-10-16.json)에 보존했다. 표시된 tensor 수×4와 파일 bytes는 header 차이 때문에 같지 않다. [7B metadata](https://huggingface.co/api/models/facebook/dinov3-vit7b16-pretrain-lvd1689m?blobs=true), [L metadata](https://huggingface.co/api/models/facebook/dinov3-vitl16-pretrain-lvd1689m?blobs=true).

두 [7B 파일 페이지](https://huggingface.co/facebook/dinov3-vit7b16-pretrain-lvd1689m/tree/main)와 [L 파일 페이지](https://huggingface.co/facebook/dinov3-vitl16-pretrain-lvd1689m/tree/main)는 연락처 공유·조건 검토 후 접근하도록 표시한다. **계정의 승인 여부는 확인하지 않았고, 공개 게이트를 계정 접근 불가로 해석하지 않는다.** Meta 직접 경로도 승인 후 URL 전달 방식이다. 가중치를 무인 공개 다운로드 가능한 것으로 등록하지 않는다. [공식 안내](https://github.com/facebookresearch/dinov3#pretrained-models), [Meta 작성 접근 FAQ](https://huggingface.co/facebook/dinov3-vit7b16-pretrain-lvd1689m/discussions/7).

코드와 가중치는 자체 DINOv3 License(2025-08-19)다. 사용·수정·재배포 조건, 재배포 시 라이선스 동봉 및 연구 발표 시 사용 인정 조항을 취득·제품화 검토에 보존한다. 이번 조회는 약관 수락이나 법률 적합성 판정이 아니다. [공식 라이선스](https://github.com/facebookresearch/dinov3/blob/6876159a11b4df116f30f667f8c9888617df0751/LICENSE.md).

공식 bbox 경로는 존재한다. `dinov3/hub/detectors.py::dinov3_vit7b16_de`는 COCO2017 head를 불러오며, 구현은 **Plain-DETR 계열**, 기본 COCO91 classes·1500 one-to-one queries·6 decoder layers다. 네 상대 깊이의 backbone feature를 사용하고 출력은 score/label/pixel XYXY다. `b0235ff7`은 head 파일명의 짧은 식별자이며 전체 파일 SHA가 아니다. 선택한 일반 **L/16**에 대응하는 공개 Hub detector constructor는 이 파일에 없다(`vitl16plus` 내부 분기는 선택한 L과 다름). [고정 head 소스](https://github.com/facebookresearch/dinov3/blob/6876159a11b4df116f30f667f8c9888617df0751/dinov3/hub/detectors.py), [Plain-DETR 구현](https://github.com/facebookresearch/dinov3/blob/6876159a11b4df116f30f667f8c9888617df0751/dinov3/eval/detection/models/detr.py).

공식 head는 **우리 TRAIN43 결함 detector가 아니다**. 기존 계획의 동결 7B/L + 동일 FPN/FCOS형 bbox head는 별도 SoliDAIR 학습 레시피다. 이번 확인은 공식 head로 자동 교체하거나 새 후보를 추가하지 않는다. 조회한 `eval/detection` 최상위에는 config/models/util만 있고 완결 bbox 학습 entrypoint는 확인하지 못했다. source 전체에 학습 기능이 없다고 단정하지 않는다. [고정 directory metadata](https://api.github.com/repos/facebookresearch/dinov3/contents/dinov3/eval/detection?ref=6876159a11b4df116f30f667f8c9888617df0751).

다음 최소 확인은 Root/권한 있는 사람이 **이미 허가된 계정에서 두 저장소의 접근 상태만** 확인하여 `granted/pending/not_requested/unknown`을 기록하는 것이다. 계정명·토큰·서명 URL은 근거물에 넣지 않고, 에이전트가 동의를 대신하지 않는다. 허용된 취득 전에 exact revision/file list·원격 선언 SHA·예산을 고정하고, 이후 실제 bytes SHA와 독립 runtime/resource proof를 별도로 검증한다. A의 최종 고정 DEV가 끝나기 전 head 구현·학습을 시작하지 않는다. 현재 두 후보 모두 실행 등록·실제 peak·성능은 미측정이며 7B의 접근 대기는 크기나 성능 실패가 아니다.
