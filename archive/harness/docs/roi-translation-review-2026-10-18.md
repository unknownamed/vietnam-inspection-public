# 사진 이동에 따른 ROI 검토 제안

기존 사진과 RGB가 같을 때의 identity 제안에 더해, 별도 API13에 **제한된 평행 이동 제안 버튼**을 연결했다. 한국어·베트남어 버튼으로 요청하며 자동 확정하지 않는다. 원 API12·기준 사진·버전·검사/보고서 이력·모델 판정과 모든 동결 소스는 보존했다.

Pillow만 사용하는 새 제안기는 같은 원본 크기, 최대1024px 변, ±32px 정수 이동,80% 이상 겹침 범위에서 동작한다. RGB/edge/분할 영역 오차와 무늬의 모호성을 검사하며 실패하면 영역을 제안하지 않고 수동 검토로 넘긴다. 회전·배율·원근 정합이나 현장 정확도를 입증한 기능은 아니다. 고정 오차 기준은 소프트웨어 보호 기준이며 확률이 아니다.

기존 reference journal을 재사용해 제안→작업자 편집·명시적 확정→기준 이전 버전 복원과 이력 보존을 검사했다. 오래된 CAS, 확정 후 편집 무효화, 새 소스 핀 불일치 차단도 확인했다. 합성 사진의17개 새 검사와48개 기존 회귀를 재사용하고 API13의3개 통합 검사를 추가해 **68개를 통과**했다. 실제 제공되는 조합 JS의 구문과 DOM 클릭·KO/VI 문구를 검사했다. 이후 실제 A512 엔진 등록으로 별도 서버를 열어 브라우저의 한국어·베트남어 초기 화면, 언어 전환·ROI 설정 필드·이동 제안 버튼과 사진/확정 전 검사 비활성을 시각 확인했다. 공식 로고·브랜드 색·문구가 표시되고 두 언어 PNG를 로컬 QA에 보존했다. 시험 서버의 private Windows Job 잔여0·source-post·8794 포트 종료를 확인했다. 공개 실사진 쌍의 정합 정확도·새 모델 추론은 수행하지 않았다.

Root의 새74개 소스 등록으로 **실제 A512 엔진·모델 등록을 구성하는 display-only 호출이 exit0**으로 완료됐다. 시험용 엔진을 사용하지 않았으며 모델 호출·서버 시작은0회다. 실제 추론은 기존 API12 영수증을 재사용한다. API13에서 새로운 추론이나 보고서 경로 전체를 검증했다고 확대하지 않는다.

```text
.venv/Scripts/python.exe -B tools/run-casting-head512-image-api-v13.py --source-freeze qa-output/roi-translation-api-v13/Root-source-freeze-v13.json --data-dir runtime/casting-head512-image-api-v12/translation-v13-readiness-v1 --check-display-only
```

같은 명령에서 `--check-display-only`를 빼면127.0.0.1:8794의 별도 페이지를 연다. 기존 검증된 환경·등록·모델이 있는 작업공간 전용이며 저장소 복제만으로 실행되지 않는다. 기본 제품 실행기는 바꾸지 않는다.

Casting A512 검사 범위는 여전히 **원본512×512 전체화면 ROI1개**다. 옮긴 전체화면 영역이 사진 바깥으로 나가면 제안을 거절하고, 수동으로 만든 부분 ROI도 원 검사 gate가 차단한다. ROI 제안 기능을 임의 ROI의7B 성능 지원이나 결함 위치 GT로 해석하지 않는다. 부분 ROI·회전/배율·다른 제품·현장 자격은 별도 남은 범위다.

로컬 검증 원장은 `qa-output/roi-translation-api-v13/verification-v13.json`과 `Root-real-engine-readiness-v13.json`, 소스 등록은 `Root-source-freeze-v13.json`이다. QA/runtime·사진·가중치는 Git 게시 대상이 아니다.

실제 브라우저 원장은 `qa-output/roi-translation-api-v13/browser-visual-v1/browser-qualification-v1.json`과 같은 폴더 `server-closed-v1.json`이다. 이는 초기 화면·설정창 시각 확인이며 새 end-to-end 모델 검사나 현장 정합 자격을 뜻하지 않는다.
