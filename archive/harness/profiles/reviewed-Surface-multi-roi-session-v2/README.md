# Surface 복수 부위 검사 연결 · 유한 기능검증

원 설치 환경·원정밀도 외부 모델 자산·Root 승인 등록이 필요합니다. 기존 원 전체화면 모델/정책/guard는 그대로이며 복수 부위는 별도 sidecar입니다.

새 승인 예산은 사용자 한 번의 검사 요청, 원 9forward, 학습·REF/CAL 0입니다. 기존 historical2 기능검증 예산은 원 자격·비용 기록으로 보존되며 초기화하지 않습니다. 새로운 finite1 승인 파일이 없으면 앱과 검사 모두 거절합니다. 1회 예약 후 실패·취소·재시작해도 같은 예산을 다시 사용하지 않습니다.

`run-owned-Surface-multi-roi-session-v2.py --session-registration <Root 승인 JSON> --sha256 <SHA> --check`는 메타데이터만 확인합니다. Root 승인 후 `--launch`로 localhost 8899 전용 CPU2/8GiB Job을 시작합니다. 기존 8898 캐시 화면과 다른 서비스는 대체하지 않습니다. 원 드레인·활성 HTTP·cancel controller idle·정확한 원 정리 영수증·자기 Job 종료 규칙을 유지합니다.

이 소스 준비는 실제 새 사진 검사나 PDF 검증 완료를 의미하지 않습니다. Root가 새 고정 예산과 실제 원 자산 결속을 검토한 뒤 실행합니다.
