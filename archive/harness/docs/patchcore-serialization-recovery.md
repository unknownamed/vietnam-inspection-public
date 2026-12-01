PatchCore whole320 V2 기록의 명시적 재검증
========================================

원본 작업 `00000000-0000-4000-8000-8f006fdccfc8`은 175장 raw 계산과 worker
exit0, private Job 및 관찰된 모든 자체 GPU PID 정리를 마쳤다. 원래 부모는
`patchcore_pipeline_batch_binding_changed`로 실패했다. 원본 보고서 SHA는
`721e1650f50ef205449906c37034cd9c31d62ea892f1729286f6dd1874a17f0b`이며
806.766초 비용과 `overall_verified=False`를 변경하지 않는다.

25개 batch의 실제 worker 요청 SHA는 모두 기본 `ensure_ascii=True`의 compact
sorted JSON과 일치했다. 원래 부모는 `ensure_ascii=False`를 사용했다. 한글
경로 때문에 byte SHA는 25개 모두 달랐고, 두 JSON을 복원한 값은 모두 같았다.
원시 25개 결과 path와 byte SHA도 일치했다. 전체 요청·은행·정책 digest의
정의는 바꾸지 않는다.

새 `patchcore_serialization_recovery.py`는 동결 부모149913의 `validate_result`
AST에서 유일한 `digest(batch)` 호출만 worker의 정확한 ASCII JSON codec으로
바꾸고, 나머지 검증 AST의 동일성을 확인한다. 원래 검증기가 같은 batch 오류를
실제로 내는 것도 확인한다. 원본 검증기가 성공했다고 표기하지 않는다.
`score_verified`는 호출하지 않는다. 그 함수의 bank→threshold→25 raw batch→
두 `score_complete_dev`→model bundle/policy 산술 구간만 AST 그대로 추출한다.
원래 함수의 artifact 쓰기는 실행하지 않는다.

원래 parent/worker/extension/scoring sources, 실제 source/runtime profile,
정확한 TRAIN499 정상 및 DEV175 membership, staged674장 byte SHA, 25개 raw
batch, 새로운 bank와 threshold spool SHA를 읽기 전용으로 확인한다. master
result도 실제 관찰 SHA `0a5e276bf532a51f59222e56828d7921fa3e8852045acf381d25b47cea4214e9`
에 고정한다. raw score와 threshold를 확률로 바꾸지 않는다. full175와 clean157,
native100과 common_top5를 각각 같은 원본 정답/좌표에서 계산한다. DEV는 이미
노출된 개발 자료이며 CAL·최종 시험·공장 전체 제품군 자격이 아니다.

보호된 새 실행은 모델·Torch·GPU·프로세스·네트워크를 호출하지 않는다. 현재의
신뢰된 read-only CPU 프로세스에만 CPU4와 BELOW_NORMAL을 설정한다. SHA는
1MiB streaming buffer/평균64MiB/s cap/900초 deadline을 사용하고, JSON은 batch
하나씩 최대32MiB로 제한한다. 전체 3.27GB feature pool은 다시 읽지 않는다.
이 도구가 새 OS 메모리 격리를 만들었다는 주장은 하지 않는다. 원래 worker의
4GiB private Job 및 runtime17158파일 전체 pre/post 확인은 핀된 원시 기록의
실제 근거로 보존한다.

실제 실행과 검토는 root가 담당한다. 기본 CLI는 도움말만 표시한다.

```powershell
.venv/Scripts/python.exe -B tools/verify-patchcore-serialization-recovery.py --execute
```

출력은 집계 counts·원본 대비 사실·SHA만 포함한다. raw prediction/grid를
출력하지 않는다. 새 증거는 아래 경로에만 exclusive 생성한다.

`qa-output/patchcore-serialization-recovery-v1/00000000-0000-4000-8000-8f006fdccfc8/`

원래 CWD·보고서·장부·비용·모델·분할은 수정하지 않는다. 새 폴더가 이미 있으면
덮어쓰지 않는다. 이후 동일 산술의 **read-only** 재생은 다음과 같다.

```powershell
.venv/Scripts/python.exe -B tools/verify-patchcore-serialization-recovery.py --verify-published
```

37개 순수 검사에서는 실제 소스 AST/작은 원본 cleanup metadata만 읽는다.
한글 codec 차이, 한식 변경 후 나머지 검증 보존, foreign path·raw 손상·일부
batch 누락·정리 불명·다른 engine failure 거부, 독점 출판과 정확 재생을 검증했다.
모델·GPU·SSH·새 Job 실행은 하지 않았다.
