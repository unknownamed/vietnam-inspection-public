# Surface 저장 분석의 복수 부위 검토

원 설치 환경·검토된 외부 모델 자산·원 Surface 저장소와 Root 승인 private 등록이 필요합니다. 이 폴더만 복사하거나 Git clone만으로 실행되지 않습니다.

`run-owned-Surface-multi-roi-session-v1.py --session-registration <승인 JSON> --sha256 <SHA> --check`는 메타데이터만 확인합니다. Root가 승인한 뒤 `--launch`로 127.0.0.1:8898을 시작합니다. 기존 CPU2/8GiB Job·소유 PID/SID/시작 시각·드레인·종료 검증을 재사용합니다. 기존 포트의 서버를 대체하지 않습니다.

원 전체사진의 저장 결과를 부위별로 연결하며 새 추론은 차단합니다. 독립적인 영역별 점수·양품·유형·확률은 생성하지 않습니다. 서버·브라우저 실제 수용 검증은 별도입니다.
