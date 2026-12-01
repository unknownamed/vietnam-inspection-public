# 복수 부위 연결과 상주 모델의 실제 기능 검증

2026-10-18 원 모델·정밀도·head·판정 정책을 유지한 기능 검증이다. 학습·REF/CAL·GT 재채점·양자화는 수행하지 않았다. 전체 제품 완료나 외부 공개 완료는 아니다.

## Surface 새 사진과 복수 부위

새 사진 등록 → 기존 전체사진 기준 선택·작업자 확정 → 두 부위의 마우스/원본 픽셀 편집·번호/이름 저장·묶음 명시 확정 → 실제 원 7B 검사 → 저장 결과의 부위 연결을 확인했다. 확정 전 검사 버튼은 비활성이었다. 원 2448×2048 사진과 native1024 9타일, 원 head/cut를 유지했다. 새 요청 1회·9forward를 89.671초에 완료했고 두 소유/자원 정리·source-post·SSH 종료 뒤에만 원 결과를 저장·연결했다.

‘하단 모서리’(400,1600,300,250)에는 원 위치 [528,1728,560,1764]가 한 곳 연결됐고, ‘우측 부위’(1600,400,600,600)에는 연결된 위치가 없었다. 전체사진 분석 결과를 부위별로 표시한 것으로, 부위별 독립 추론·합불·유형·확률은 산출하지 않았다. 위치가 없거나 범위 밖인 곳을 정상으로 바꾸지 않는다. 원 Surface 성능 분모·GT는 그대로다.

작업자 관찰을 원 분석과 구분해 R1로 저장하고 KO/VI 전환 후 재열람했다. 수정 중 인쇄는 차단하고 저장된 차수만 인쇄에 사용한다. 실제 자기 세션 종료·Job잔여0·포트 닫힘·source-post 후 같은 주소/저장소로 다시 시작했고 사진·확정 ROI·매핑·R1 원문이 그대로였다. 이 재시작의 새 추론은 0회이며 SQLite의 기능검증 1회 claim도 초기화하지 않았다.

이 별도 후보는 로컬 포트8899다. 1회 기능검증 예산을 소비한 검증 경로이며, 임의 사진의 반복 운영 권한이나 새로운 안정 릴리즈로 확대하지 않는다. 기존8898 캐시 매핑과 v12·원 Surface/Thread/Team 서비스는 보존한다. 이전 캐시 매핑의 ROI 변경 후 현재 보고서 차단·원 차수 이력 보존도 재사용한다.

## KO/VI PDF

실제 출력에서 모바일 표 스타일이 A4 인쇄에 적용돼 2페이지로 갈라지던 문제를 새 CSS2의 인쇄 전용 규칙으로 수정했다. 이전 소스·출력은 보존했다. 저장된 과거 ROI3/R1을 새 표시 버전으로 다시 출력했고 KO/VI 각각 흰 배경 A4 1페이지의 모든 렌더 페이지를 시각 확인했다. 과거 보고서는 ‘현재 검사 아님’ 표기를 유지한다. 원 분석 근거 링크·부위 확대·실제 위치 수·저장된 작업자 관찰만 표시한다.

사진은 SoliDAIR/THL Surface 공개 자료다. 원 출처와 CC BY-SA 4.0 이용조건, 오버레이/확대/보고서 변경 고지를 PDF 동반 안내에 보존했다. 사설 회사/팀원 사진이나 모델 자산은 PDF·공개 패키지에 넣지 않는다.

## Team 원 모델 상주·연속 검사·취소·재시작

로컬 4070 Ti에서 원 DINOv2 ViT-S/14와 공유 AMF/ANMF head를 한 번 적재한 뒤 서로 다른 사진 등록 요청 두 건을 같은 worker에서 처리했다. 이번 상주 실측은 ANMF 프로필의 연구용 고정 입력이며 AMF 성능 측정으로 확대하지 않는다. 각1forward·재적재0회, 엔진 구간 0.797/0.500초였고 이전 실제 raw MAX·cut·판정·semantic PNG와 일치했다. 이 시간은 업로드/ROI/보고서 전체 지연이 아니다. 보존된 raw logit 격자가 없어 격자 전체 오차는 미측정이다.

모델 최초 적재는 1.906초, 두 요청의 Torch 최대 할당은 각각88,849,408/89,852,928바이트다. WDDM의 PID별 NVML 메모리는 미제공/null이며 Torch 할당을 전체 VRAM으로 표시하지 않는다. 실제 PID/시작/SID/cwd/CPU affinity/GPU UUID와 상주 세션의 보호 관측을 확인했다. 정상 요청 뒤에는 worker를 유지했다.

별도 요청 한 건이 실제 게시·활성화된 상태에서 취소를 요청했다. 결과는 폐기·미승격·재사용 불가로 남겼고 자기 Job 잔여0·두 GPU 부재·source-post를 확인했다. 취소 요청의 실제 forward 수는 미확인/null, 상한1이며 0회나 정상 결과로 바꾸지 않는다. 자동 재시작·재시도는 없었다.

취소 폐쇄 후 정확한 자기 API를 종료하고 같은 포트8897/같은 저장소/같은 원 등록으로 수동 재시작했다. 새 적재1·새 검사0으로 ready를 확인했고 이전 두 결과·semantic PNG·KO/VI 보고서 네 개가 원 바이트와 같았다. 취소된 세 번째 사진에는 현재 결과·보고서 이력이 없었다. 새 건강한 상주 worker는 유지한다. 이는 서비스 재시작 검증이며 OS 재시작·외부 고정 HTTPS 자격은 아니다. 기존 Windows 파일 lease 충돌과 클라이언트 메타데이터 검사 실패도 원 이력에 보존했다.

## Team 저장 semantic 결과의 복수 부위

원 상주 모델·등록·저장소를 바꾸지 않고 별도 CPU 화면(8900)에서 이전 실제 결과를 엄격한 retained verifier로 읽었다. 마우스·원픽셀 수치로 상단부/하단부 두 영역을 저장·명시 확정한 뒤 원 native semantic PNG를 연결했다. 이번 입력의 두 영역 표시 픽셀은 각각0이며, 영역 합불·유형·확률·instance 박스는 산출하지 않았다. 새 모델 적재/추론은0회다. 이 연구용 입력을 AMF/ANMF 정확도 평가나 외부 릴리즈 샘플로 바꾸지 않는다.

KO/VI 부위 보고서와 작업자 의견 R1을 확인했다. 캐시 전용 화면의 실제 query POST는 HTTP423으로 차단됐다. 새 CPU owner에는 모델/worker/query 디렉터리가 없었고 기존8897 worker는 같은 owner/load1/query0·ready를 유지했다. 새 화면은 원 모델을 attach/STOP/retire하지 않는다. 새 사진부터의 Team 복수 부위 query 통합 완료와 구분한다.

## 다음 실제 범위와 원 증거

Team 새 사진부터의 복수 부위 query 흐름, 원 7B의 실제 제품용 상주 연결, 통합 다운로드 릴리즈 반영과 고정 HTTPS 외부 검증이 남아 있다. 기존 고정2입력 상주 프로토타입을 실제 제품 API 완료로 쓰지 않는다. Cloudflare 대시보드 로그인은 실제 확인했으나 앱 생성 화면이 이메일 계정 확인을 요구했다. 계정 확인·배포 권한과 좁은 Pages/외향 중계 소스를 확인한 뒤 허용된 경로에서 진행한다. 과거 거절된 게이트웨이를 다른 도구/터널로 재실행하지 않는다. 원 거절은 `blocked by policy`이며 구체 사유는 제공되지 않았다. 이를 Cloudflare 전체 금지로 단정하지 않는다.

현재 [사용자 계약](current-user-operating-contract-2026-10-18.md)과 [계획v8](../configs/product/product-functional-completion-first-v8.plan.json)을 따른다. 안정 릴리즈·외부 운영·후속 한정 보강의 실제 자격 전 새 성능 실험은 보류한다.

원 영수증은 로컬 `qa-output/product-release-actual-v1`의 `Root-Surface-multiROI-fresh-query9-auto-link-qualification-v2.json`, `Root-Surface-multiROI-fresh-R1-stop-restart-qualification-v1.json`, `Root-Surface-multiROI-KO-VI-PDF-print2-visual-qualification-v2.json`, `Root-Team-warm7-same-store-restart-and-history-qualification-v3.json`, `Root-Team-warm-multiROI-actual-cached-semantic-qualification-v2.json` 및 각 원 worker/취소 영수증이다. 이 사적 실행 파일·사진·가중치를 GitHub에 게시한다는 뜻이 아니다.
