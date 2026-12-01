# 선정 7B 실제 API·ROI·보고서 연결

2026-10-17에 **Casting 512×512 전체 화면 ROI 한 개**의 개발 검사 경로를 실제 HTTP 요청으로 확인했다. 기존 R18 실행 프로그램·저장물과 주력 선정 v3는 그대로 보존한다. 전체 제품군 지원이나 현장 운영 자격을 뜻하지 않는다.

## 실제 확인한 흐름

사진 등록 → 원본 RGB 정규화 → ROI 저장 → 서버 소유 입력·실제 native crop 생성 → 보호된 연구실 7B query → 소유·GPU 정리 → 원 좌표 의심 영역 → 한국어/베트남어 근거·보고서로 연결했다. API가 보낸 실행 파일·GPU·가중치 경로를 사용자가 HTTP 본문으로 지정할 수 없다.

- 원 실행 `00000000-0000-4000-8000-a43bf97dd93c`: **새 query 1 forward · 80.812초 wall**. 모델 적재·공유 보호·정리를 포함하며 순수 추론 속도가 아니다.
- 기존 정상 참조 REF32·정상 보정 CAL64·512MiB bank·동결 cutoff를 재사용했다. **REF/CAL 재계산 0회, 학습 0회**다.
- 기존 고정 사진과 실제 crop의 raw RGB·특징 SHA가 같고, 전체 32×32 지도·점수·판정의 오차는 **0**이다. 이는 파이프라인 일치 확인이며 새로운 정확도 표본이 아니다.
- 이상 점수 **0.2289934158**, 정상 CAL64 MAX 기준 **0.1622229815**, strict `>` 판정이다. 점수는 확률이 아니다. 기준 초과 patch의 4방향 연결 영역을 원본 16픽셀 단위 박스로 표시했다. 이 사진에서 예측 박스는 **10개**다. 원 instance GT가 없어 위치 정확도를 채점하지 않았다.
- 종료 후 두 번의 UID·시작 시각·cwd·PGID/cgroup·GPU 점유 확인과 소스 불변 검사를 통과했다. 타인 상주 프로세스 두 개는 유지했다. 실행 전 GPU3 여유 **33,684MiB**, RAM 약 **75.35GiB**, 메모리 PSI full avg10 **0**, GPU 사용률 **0%**였다.
- 검사 후 ROI 변경 시 현재 findings·결과·보고서는 무효화한다. 변경 전 revision의 보고서·원본 ROI·근거는 검증 후 **과거 검사 기록**으로 열며 현재 판정과 구분한다.

최종 원장: `qa-output/dino-7B-operator-crop-api-v3/Root-API-crop-qualification-v4.json` · SHA `c52dde323ccde2af8418548357a2a1cd27f98c78408b38f028380409db0201c6`. 원 입력·결과·시간·소유 영수증은 runtime/qa-output에 보존하며 Git에는 올리지 않는다.

## 실행 방법과 지원 범위

기존 자산과 등록 원장이 있는 개발 PC에서 별도 저장소로 실행한다.

```powershell
.venv/Scripts/python.exe -B tools/run-dino7b-development-api-v4.py --source-freeze qa-output/dino-7B-operator-crop-api-v3/source-freeze-v3.json --store runtime/dino7b-api-pilot-v3 --serve --port 8788
```

`http://127.0.0.1:8788`에서 품번 **CASTING512-DEV**, 제품 분류 `other`, 정면, 원본 **512×512**, 전체 화면 ROI 한 개만 지원한다. 현재 화면은 이 범위를 명시한다. 다른 크기·부분 ROI는 추론 전에 차단한다. 연구실 자원·보호 확인이 안 되면 실행하지 않는다. 가중치·기존 정상 bank·자격 증명·런타임·로컬 등록 원장이 없는 새 checkout에서 이 명령만으로 실행되는 독립 배포물이 아니다. API 생성·보고서 열람은 모델을 새로 실행하지 않는다.

추론은 [새 v2 입력 실행기](../tools/run-lab-dinov3-7b-operator-crop-query-v2.py), 실제 엔진은 [v3 엔진](../mnc_harness/dino7b_roi_api_v3.py), 보고서 이력은 [v4 API](../mnc_harness/dino7b_roi_history_api_v4.py)가 담당한다. v2/v3 동결 파일을 수정하지 않고 후속 기능을 별도 버전으로 연결했다. v2 엔진은 정상 보고서 문구 수정 전에 동결된 미실행 보존본이다. v3까지의 현재 결과 전용 report 경로는 v4에서 과거 revision 검증·열람을 추가했다.

첫 HTTP 검사 스크립트는 모델명의 대소문자를 잘못 비교해 보고서 검사에서 멈췄다. 실제 query는 성공·정리됐다. 추가 모델 실행 없이 보존 결과로 보고서 검사를 이어갔다. 이어 확인한 과거 report 열람 제한은 v4에서 최소 수정했다. 실패 QA 원본·성공 실행·후속 CPU 확인을 각각 보존했고 모델 실패나 성능 0으로 기록하지 않았다.

## ROI 기준 버전 목표의 현재 상태

[승인된 최종 흐름](roi-review-workflow-v1.md)은 유지한다. 이번 독립 CPU 작업으로 다음 기반을 추가했다.

- [ROIReferenceReviewStore](../mnc_harness/roi_reference_review_v1.py): 불변 기준 사진·출처·새 버전·이전 버전 선택, 사진별 제안·편집·확정, 변경 시 기존 검사 무효화와 확정 바인딩. **17개 테스트 통과**. 기존 ManualROIStore의 원자적 저장·이력을 재사용한다.
- [ROI 제안 fallback](../mnc_harness/roi_alignment_proposal_v1.py): 정확히 같은 RGB 사진에서만 identity 제안을 만든다. 다른 사진은 좌표를 복사하지 않고 수동 검토를 요구한다. 어떤 제안도 자동 확정하지 않는다. **7개 테스트 통과**. 현재 환경에 OpenCV가 없어 회전·배율·이동 정합은 구현하지 않았다.
- 7B scope·patch 표시 검사 **10개**, 새 parent/worker/guard의 입력·보호 검사 **14개**를 통과했다. 전체 환경 검사를 반복하지 않았다. 실제 API 1 forward와 독립 CPU 상태 구현을 병행했다.

이 상태 모듈들은 아직 첫 화면의 기준 버전 선택·새 기준 사진 UI·확정 승인과 실제 7B 실행에 연결하지 않았다. 따라서 **전체 ROI 자동 제안·검토 흐름 완료가 아니다**. 다음은 이 상태와 실행을 연결하고, 정상 보정과 위치 표현을 유지하는 범위에서 부분 ROI·정합을 한 원인씩 검증하는 작업이다.

검출률95%·정상 오탐률2%, 원 instance GT 범위의 위치 재현율/정밀도90%, 지원 유형 macro F1 0.90 목표는 그대로다. 이번 연결로 기존 성능 수치를 올리거나 지원 불량 유형·원인·확률을 추가하지 않았다. 7B의 SoliDAIR 정상 참조·임의 ROI·현장 성능은 여전히 미측정이다. 기존 후보 비교는 재개하지 않았다.
