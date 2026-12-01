# 검증된 Windows 700 상태의 연구실 복귀

실제 CPU 반환 `7a0a4ce4…`는 580.7565초에 완료됐고, 고정 validator와 독립 재검증을 통과했다. 원시 보고서 `81c3441b…`와 새 LAB payload `96121da8…`를 TRAIN 등록에 결합했다. 실제 TRAIN은 아직 시작하지 않았다. 기본 CLI는 계산이나 접속을 시작하지 않는다.

입력은 실제 V6 전체 validator가 확인한 700 업데이트·11,090 노출·커서 `epoch=11,index=112`다. 보고서 `5481d379…`, payload `30ad7e84…`, 불변 6행 snapshot `0913d866…`을 고정한다. 원래 V6 validator의 `run.json` 읽기만 이 snapshot에 명시적으로 연결하여 후속 원장을 읽거나 덮어쓰지 않고 재생한다.

V7의 추가 실패는 정확한 7행 snapshot `0fbaa3ad…`, 실패 보고서 `d2584e31…`, GPU 단계 `f2cee8b2…`, Root RCA `645dc6cc…`로만 허용한다. 동결된 V7 native cleanup·CONTROL publication validator와 실제 소스 closure를 다시 확인한다. 실패 12.281초와 미검증 GPU 사용 상태를 보존하며, 새 학습 진도로 승격하지 않는다. 다른 행·수정된 비용·새 활성 소유·다른 tip은 차단한다.

CPU 작업자는 기존 소유 FD·전체 SHA·속도·시간 제한을 사용하고 `weights_only=True`, CPU 대상으로 상태를 읽는다. 모델·optimizer·Python/Torch/저장 CUDA RNG·cursor·FP32 설정의 정확한 typed-state 지문을 보존하고 `binding.runtime_pins_fingerprint`만 LAB A5/geometry 경로에 맞춘다. 원 A5 publisher로 새 UUID의 불변 세대를 만든 뒤 CPU 재로드와 전체 상태 동등성을 확인한다. CUDA 문맥 생성이나 RNG 복원은 하지 않으며 향후 두 플랫폼의 연산이 비트 단위로 같다는 주장도 하지 않는다.

원 Linux runtime 21,218개 파일·TRAIN 542 입력·게시 소스의 무결성을 전후 확인한다. 기존 보호 CPU 4개·RAM 8 GiB·호스트 여유 32 GiB·리스 5초·900초 한도를 유지하고 두 실제 정리 관측과 SSH 종료를 요구한다.

실행과 공유 owner CAS는 원래 f0 TRAIN 잠금과 공통 로컬 실행 mutex 안에서 수행한다. Root가 정확한 현재700·활성 소유 없음 확인 후 `lab_cuda`를 선택해야 한다. CPU migration은 공유 학습 tip을 바꾸지 않는다. 새 개인 장부는 LAB 원래 네 행, Windows 원래 다섯 행과 V6/V7 추가 이력·실패·복구 비용을 보존한다. 원래 두 장부와 입력 payload는 읽기 전용이다. 같은 claim이나 실패를 새 설정으로 지우고 반복하지 않는다.

TRAIN 후속은 별도 `run-lab-dfine-train-return.py`다. 새 frontend V3가 원 A5 main의 정상 반환(0 또는 일시정지75) 뒤 실제 synchronize·새 마지막 quiet release를 거쳐 완료 marker를 낸다. 새 guardian은 정확한 TRAIN source에 한해서만 이 marker를 G4 종료 대기에 사용한다. G4의 실제 wait·두 번 부재·0.5초 보호 loop·모든 타 작업 보호 한도는 그대로다. 최초 remote TRAIN claim은 새 CPU UUID가 아니라 이전 실제 LAB `6aa`의 claim/approval을 잇는다. 매 chunk는 새 실제 공유 자원 입장을 수행한다.

Root가 두 잠금 아래 backend를 선택한 뒤 CPU 반환을 완료했다. 논리적 학습 tip은 기존 Windows700/source `5481d379…`/payload `30ad7e84…` 그대로이며 migration만으로 진도를 바꾸지 않았다. 다음 단계는 새 실제 공유 자원 입장을 거치는 보호된 첫 LAB chunk다. 실제 GPU 워밍업 `63f0dfa0…`은 운영 근거이며 단독 TRAIN 권한이 아니다. 이 문서는 새 학습이나 성능 성공을 주장하지 않는다.
