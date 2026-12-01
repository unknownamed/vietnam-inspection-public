# Codex 계획 호출 경계

실행 권한은 2026-10-16 사용자 요청으로 허용됐다. 실제 AI 계획 제공자는 아직 활성화하지 않았다. `CodexCliTransport`의 기본값은 `execution_enabled=False`이며 이 상태에서는 파일, 실행기, 자식 프로세스를 만들지 않는다. 연결과 합성 시험 성공은 실제 AI 계획 실행 증거가 아니다.

`CodexCliTransport(root, codex_executable, *, auth_home=None, model=None, reasoning_effort="high", execution_enabled=False, executor=None, timeout_seconds=900, memory_limit_mb=4096)`는 `{prompt: str, schema: dict}`만 받는다. 실행 파일, 인증 경로, 모델, 옵션, 실행 여부는 신뢰된 생성자 설정이다. HTTP 입력이나 모델 제안으로 바꾸지 않는다. `model=None`은 CLI 기본 모델을 요청한다는 뜻이며 실제 모델 식별자는 알 수 없는 상태로 유지한다.

반환값은 다음 필드만 포함한다.

```json
{"schema_version":1,"ok":false,"proposal":null,"usage":null,"cleanup_verified":true,"error_code":"execution_disabled","receipt_path":null}
```

`usage`는 실제 `turn.completed`를 관찰한 경우에만 입력·출력 토큰 수를 제공한다. 키는 `input_tokens`, `cached_input_tokens`, `output_tokens`, `reasoning_output_tokens`다. 입력·출력 합계는 0 이상의 정수여야 한다. 생략된 캐시·추론 세부 값은 `null`로 보존한다. 알려지지 않은 값을 0으로 바꾸지 않는다. 비용에 쓰는 총 토큰 수는 **입력 + 출력**이며 캐시·추론 세부 값을 다시 더하지 않는다. 오류가 생겨도 확인한 사용량은 반환한다.

Windows의 기존 `CpuWorkerExecutor`가 Python worker를 개인 Job에 할당한 뒤 시작한다. native `codex.exe`는 그 자식이므로 같은 Job에 속하며 breakaway를 허용하지 않는다. 각 요청은 UUID 임시 디렉터리와 별도의 비어 있는 agent 작업 디렉터리를 사용한다. 부모 실행기는 성공·실패·시간 초과 모두 Job의 남은 자손을 종료하고, 소유 임시 자료를 삭제하고, 영수증만 남긴다. `ok=True`는 최종 JSON과 스키마, 실제 입력·출력 사용량, Job 정리, 임시 자료 삭제가 모두 확인된 뒤에만 반환한다. Job은 수명과 자원 경계이며 임의의 신뢰할 수 없는 코드를 안전하게 실행하는 보안 샌드박스는 아니다.

native 실행 파일만 받으며 `.cmd`, `.bat`, `.ps1` 또는 shell은 사용하지 않는다. 현재 호환성 기준은 npm의 native Windows x64 Codex 0.162.1이다. 실행 파일의 정확한 절대 경로·SHA-256, native 패키지 버전·메타데이터 SHA-256, 전송 코드·worker·프로세스 실행기 코드, 모델·추론 설정과 실행 제한을 `fingerprint` 속성에 결합한다. 설정한 뒤 파일 내용이 바뀌면 실행 전에 실패한다. 버전을 자동 업데이트하거나 실제 추론으로 시험하지 않는다.

사용하는 CLI 명령은 `codex.exe exec --ignore-user-config ... -`이며 `exec`를 실행 파일 바로 다음에 둔다. 옵션은 `--ignore-user-config`, `--json`, `--output-schema`, `--output-last-message`, `--sandbox read-only`, `--ephemeral`, `--skip-git-repo-check`, stdin `-`다. `approval_policy="never"`, `web_search="disabled"`를 고정하고 `shell_tool`, `unified_exec`, `apps`, `plugins`, `hooks`, `multi_agent`, `skill_search`, `shell_snapshot`을 끈다. 작은 추론 토큰 예산을 고정하지 않는다. 계획자에게 원본 프로젝트·서버 경로나 추가 접근 권한을 부여하지 않는다. 로컬 스키마 검증은 제안 스키마에 필요한 타입·속성·배열·범위·`enum`·`const`·`anyOf`·`oneOf`·내부 `$defs` 참조를 확인하며 외부 참조를 거절한다. 상위 계획 공급자의 최종 계약 검증도 필요하다.

인증은 명시적인 `auth_home`을 native 자식의 `CODEX_HOME`에 지정한다. 인증 자료를 복사하거나 읽어서 전송하지 않는다. worker와 native 환경은 부모의 API 키·프록시·자격 증명 변수를 상속하지 않으며 `HOME`과 `USERPROFILE`은 비어 있는 임시 agent 디렉터리를 가리킨다. 인증 홈의 계정 파일은 CLI가 직접 사용한다. 사용자 설정·MCP·플러그인·hooks를 추가하지 않는다.

프롬프트는 명령행이 아닌 임시 stdin 파일로 전달한다. stderr는 NUL로 버린다. stdout JSONL은 전체 2 MiB, 줄당 128 KiB로 제한하며 이벤트·추론 본문을 저장하지 않는다. 최종 agent 메시지와 실제 사용량만 일시적으로 추출한다. 사용량은 `usage-checkpoint.json`에 원자적으로 기록되어 실행기가 정리 전에 영수증에 보존한다. 프롬프트·스키마·최종 메시지·체크포인트는 정리 후 남지 않는다. native 비정상 종료, `turn.failed`, 잘못된 JSON, 미확인 사용량, 시간·크기 제한, 정리 증거 부재는 모두 실패다. 기본 900초·4 GiB이며 생성자에서 더 작은 값이나 최대 3600초·16 GiB 범위로 조정할 수 있다.

공식 동작 참고: [비대화형 실행](https://learn.chatgpt.com/docs/non-interactive-mode), [CLI 명령](https://learn.chatgpt.com/docs/developer-commands?surface=cli). 실제 설치본의 `--help`로 옵션 호환성을 별도 확인했으며 실제 AI 요청은 하지 않았다. 테스트는 표준 라이브러리의 명시적 fake native 프로세스와 fake Python worker만 사용한다.

2026-10-16 로컬 준비 검사에서도 native `0.162.1-win32-x64`와 고정 실행 파일·패키지 SHA가 일치했다. 인증 파일의 존재만 확인했으며 내용을 읽거나 복사하지 않았다. 인증 유효성과 실제 모델 식별자는 아직 검증하지 않았다. 공식 비대화형 문서의 JSONL 사용량·스키마 출력·기존 인증 재사용 규약도 다시 확인했다. 실제 활성화에는 기존 비교 factory의 실제 seed·자료/모델 bundle·WSL 매핑과 세 소유 실행 역할 등록, 활성 모드 transport 지문과 지속 사용량 장부가 필요하다. 세부 준비 기록은 `qa-output/comparison-autonomy-local-readiness-2026-10-16.json`이다. 이 생성자 검사는 AI 요청이나 자율 개선 실행 성공을 뜻하지 않는다.
