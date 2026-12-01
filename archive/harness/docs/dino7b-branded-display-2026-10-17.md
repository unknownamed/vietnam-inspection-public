# 선정7B 화면·보고서 표시 v7

선정7B의 기존 v5 실행 경로 위에 회사 로고·색·한국어/베트남어 문체를 적용하는 별도 표시 버전을 연결했다. 실제 홈의 HTTP·API JSON과 베트남어 홈 화면을 확인했다. 한국어/베트남어 보고서는 원v5 r6의 검증된 HTML을 별도 QA 정적 미리보기로 확인했다. 새 모델 추론·optimizer 갱신은0회이며 v7에서 모델 실행이나 원 이력 저장소 재생을 다시 검증했다고 주장하지 않는다.

## 표시 변경

공식 회사 로고의 원본145×61 PNG·3,911바이트·SHA `cc2a5ce58254bcd1431fb7a7b401870e5c85d5ee710f4f9dd1bbf0b42b9beddf`를 그대로 사용한다. 출처는 기존 `mnc_harness/branding_static/SOURCE.json`과 [로고 확보 이력](company-branding-v1.md)을 따른다. 로고 주황 `#E35929`, 본문 `#231F20`, 흰 글자 주요 버튼 `#B94014`, 흰색·밝은 회색 바탕을 적용했다. 파란 점선 ROI와 빨간 실선 의심 위치의 의미는 유지했다.

보고서 머리말은 `품질검사` / `KIỂM TRA CHẤT LƯỢNG`, 제목은 `부품 검사 보고서` / `Báo cáo kiểm tra chi tiết`로 표시한다. 기본 제품군 값 `other`에 대응하는 `기타` / `Khác` 행은 화면에서 숨긴다. 원API·DB 값은 유지한다.

빈 항목과 고정된 미산출 유형·원인 대체 문구를 숨긴다. 변경 대상은 알려진 renderer의 metadata 행과 점수 근거 문단뿐이다. 작업자 자유입력·실제 관찰을 일괄 치환하지 않는다. 문서의 개발 검사·현장 성능 미검증 범위, 조작 안내, 원 점수·기준은 보존한다. 유형·확률·원인·조치를 새로 산출하거나 추정하지 않았다.

## 원 실행과 표시 등록 분리

모델 실행의 기존50개 동결 소스와 v5 source-freeze SHA `9c0ca25701260b2c421924b8e8d2ee73fc151a4dd02e9223776f1acf6b0308b0`를 그대로 사용한다. v6 표시7핀 SHA `330177983797004e399ed5a3cf282ccf0bbeff3728646b489d344dbc7e6b1a42`와 새 v7 표시3핀 SHA `1f8e2aedad62c32dc47cdaa960f9ff2aeda43a4b2756216cd7ba9f1584d2a8b3`를 별도 등록했다. 소유 query·입력 broker·ROI 확정·원 이력 검증을 우회하지 않는다.

원v5 store identity는 원 디렉터리·DB 경로에 결합돼 있다. 복사본의 identity를 고치거나 원 저장소를 열어 표시 검증에 사용하지 않았다. 새 비어 있는 pilot store의 홈·GET JSON만 확인하고, 보존 보고서는 제품API에 가짜 이력 경로를 추가하지 않은 별도 QA static preview로 구분했다. R18 기본 프로그램·원v5 보고서와 기록은 보존했다.

표시 모드 확인 명령은 다음과 같다. 기존 가중치·환경·로컬 실행 등록을 이미 보유한 개발 환경용이며 저장소 복제만으로 모델 실행 자격이 생기지 않는다.

```powershell
.\.venv\Scripts\python.exe -B tools/run-dino7b-branded-development-api-v7.py --source-freeze qa-output/dino-7B-reference-review-api-v5/source-freeze-v5.json --presentation-freeze qa-output/dino-7B-branded-reference-api-v7/presentation-source-freeze-v7.json --check-display-only
```

실제 홈 확인에는 새 pilot store와 `--serve --display-only --store runtime/dino7b-branded-reference-api-v7-pilot --port 8790`을 사용했다. 이 모드는 GET/HEAD/OPTIONS만 허용하며 변경·분석 요청은 모델·기록 접근 전에 차단한다. 일반 실행 모드의 새로운 모델 query는 이번 표시 검증 범위에 포함하지 않았다.

## 검증 범위

v6의 focused7개 검사를 재사용했고 바뀐 renderer 조건3개만 추가 검사했다. 실제 HTTP의 health/config/빈 검사목록 JSON3종은 원v5 baseline과 같았다. Content-Length·로고·표시 스크립트와 별도 KO/VI 정적 보고서 bytes를 확인했다. 브라우저에서 베트남어 홈·한국어/베트남어 보고서의 로고·색·행 숨김·문체·ROI 의미 색을 확인하고 두 임시 서버·launcher·리스너를 소유 증거로 정리했다.

원 증명은 로컬 `qa-output/dino-7B-branded-reference-api-v7/Root-display-qualification-v7.json`, SHA `240e4d1ca50a753428f5d85b94bce8ac9ac1f817a7df5c18ecdec43c5d520710`이다. 새 ML·SSH·GPU 작업 없이 진행했으며 활성 SoliDAIR 평가 소스와 작업을 변경하지 않았다. 이는 독립7B 배포·새 제품군·자동 정합·현장 성능의 검증 완료를 뜻하지 않는다. 원 실제 검사 연결 범위는 [v5 검사 연결](roi-reference-7b-integration-2026-10-17.md)을 따른다.
