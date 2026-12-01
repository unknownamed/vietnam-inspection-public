# ROI 기준 버전·작업자 확정·선정7B 실제 연결

2026-10-17에 **Casting512 전체 화면 ROI 한 개**의 개발 범위에서 기준 버전 선택→사진별 제안/수동 수정→작업자 확정→실제7B 검사→한국어/베트남어 보고서를 확인했다. [승인 목표](roi-review-workflow-v1.md)의 버전·검토 상태를 실제 실행 경로에 연결한 결과이며 회전·배율 정합이나 임의 ROI 지원 완료는 아니다.

## 실제 실행과 확인

새 공개 DEV 사진 한 장을 결과 전에 고정했다. 이전 CLI/API의 첫 사진과 다른 원 DEV 마지막 사진이다. 기존 REF32·CAL64·bank·가중치·cutoff를 그대로 사용했다. **ROI 기준 사진은 기하 영역 설정용이며 모델의 정상 REF/CAL에 편입하지 않았다.**

| 확인 항목 | 실제 결과 |
| --- | --- |
| 기준 등록 | 기준 사진·출처·허용 범위·개발용 표시·v1/v2·parent·SHA 보존 |
| 확정 전 검사 | 실행 시도 0회·소유 잠금 없음 |
| 다른 사진의 자동 제안 | 실패를 표시하고 좌표를 복사하지 않음·수동 편집 후 확정 |
| 실제 query | run `00000000-0000-4000-8000-745f16242d76` · **1 forward · 79.547초 wall** |
| 재사용 | REF/CAL 재계산0회·새 optimizer0회·기존 정상 bank 그대로 |
| 파이프라인 일치 | raw RGB·특징 SHA·전체32×32 지도·점수·판정 일치·최대 오차0 |
| 출력 | 점수0.0992280245 < 기준0.1622229815·기준 초과 patch 없음·작업자 검토 대기 |
| 근거 연결 | 기준v2·입력 사진·최종 ROI·확정 작업자/시각·모델/정책·실제 실행 영수증·KO/VI 보고서 |
| 검사 후 변경 | 현재 결과·보고서 차단·기존v2 검사 보고서를 과거 이력으로 보존 |
| 이전 버전 | 실제 브라우저에서v1 재선택·적용·수동 확인 요구·기존v1/v2 모두 보존 |
| 정리 | 두 소유/GPU 점유 관측·source-post·소유 잠금 해제 확인 |

위 점수는 확률이 아니며 자동 OK 승인이나 새로운 정확도 측정도 아니다. 기존에 노출된 공개 DEV 사진의 **실행 연결 확인**이다. 원 GT·분할·CAL·목표를 변경하지 않았다. 기존 R18 제품과 이전 동결 버전을 그대로 보존했다.

원장: `qa-output/dino-7B-reference-review-api-v5/Root-reference-query-qualification-v5.json` · SHA `0637d24136b5fbd1a5f5ba0a9552e7aa881072db326bbe5eb1b1bd2606bd9f21`. 입력·원 출력·시간·영수증·HTML·화면 캡처는 로컬 QA에 보존하며 Git에 올리지 않는다.

## 실행

기존 가중치·bank·승인된 개발 자산·연구실 보호 연결과 로컬 실행 등록 원장이 있는 PC에서 실행한다.

```powershell
.venv/Scripts/python.exe -B tools/run-dino7b-development-api-v5.py --source-freeze qa-output/dino-7B-reference-review-api-v5/source-freeze-v5.json --store runtime/dino7b-reference-review-api-v5 --serve --port 8789
```

첫 화면의 `ROI 기준`에서 거래처·품목·촬영면·버전을 선택한다. `ROI 설정`은 이전 기준 사진을 수정용으로 불러오거나 새 기준 사진을 등록하며 새 버전을 저장한다. 현재 사진의 ROI 편집은 기준 버전을 변경하지 않는다. 모든 제안은 작업자 확정이 필요하다. 검사 뒤 ROI/기준을 바꾸면 다시 확정·검사해야 한다.

실행 범위는 여전히 **CASTING512-DEV / other / front / 원본512×512 / 전체 화면 ROI 한 개**다. 이 프로그램은 로컬 등록 원장·연구실 모델/환경에 의존하는 별도 개발 콘솔이며 독립 배포물이나 현장 승인 제품이 아니다. 기본 R18 실행기는 교체하지 않았다.

## 구현과 검증 범위

- [기준/사진별 상태](../mnc_harness/roi_reference_review_v1.py) 17tests, [제안 fallback](../mnc_harness/roi_alignment_proposal_v1.py) 7tests를 재사용했다.
- [REST](../mnc_harness/roi_reference_api_v1.py) 새9tests, [실행 확정 gate](../mnc_harness/roi_reference_execution_v1.py) 새15tests가 통과했다. 실제 Store·원자적 ROI 무효화와 명시적 모의 backend로 동시 변경·이력/변조·확정 전0회·정리 불명 잠금 유지를 확인했다. 모의 테스트와 위 실제7B query를 구분한다.
- [v5 API](../mnc_harness/dino7b_roi_reference_api_v5.py)는 소유 예약 전에 확정을 확인하고 실제 실행 뒤 다시 같은 바인딩을 확인한다. 새 영수증은 기준 ID/버전·원 사진·ROI·확정 이력·실제 실행을 함께 묶는다. 과거 보고서는 당시 자료와 소유 실행을 재검증한다.
- [새 화면 overlay](../mnc_harness/roi_inspection_static/reference-review-overlay-v1.js)는 기존 수동 ROI·provider·7B 화면을 재사용한다. 합성 JS 문법 검사와 실제 KO/VI 브라우저의 버전·미리보기·수동 확인·검사 차단을 확인했다.

**회전·배율·이동 정합은 미구현**이다. 현재 환경에 OpenCV가 없어 정확히 같은 RGB에서만 identity 제안을 하고 다른 사진은 수동 확인으로 넘긴다. 이를 정합 성공·자동 승인으로 표시하지 않는다. 부분 ROI와 다른 제품의 정상 등록/보정·성능, 지원 유형 분류, 실제 공장 성능과7B 독립 배포는 남아 있다. [성능 목표](../configs/evaluation/product-development-targets-v2.json)는 유지한다.
