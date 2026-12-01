# 800 이후 host-pressure 중단: 최소 재개 경로

2026-10-16. 완료된 고정 보고서와 소스만 읽은 권고다. 새 자원 조회·모델·SSH·장부/registry 조작은 하지 않았다. 현재 근거는 **800 qualified /819 observed, recovery pending**이다. 실제 CPU 복구 결과가 나오기 전819를 처리량·평가 자격으로 승격하지 않는다.

| 실제 구간 | 분모와 범위 | updates/min | crops/min |
| --- | --- | ---: | ---: |
| Windows V6,650→700 | durable50 /790 exposures, 전체782.703s | 3.833 | 60.559 |
| LAB,700→800 | durable100 /1590 exposures, 전체1730.589s | 3.467 | 55.126 |
| LAB 중단,800→819 | journal 관측19 /294 exposures, 전체370.211s. **미자격** | 3.079 | 47.649 |

이는 전체 시도당 진행률이며 순수 모델 연산이나 하드웨어 속도가 아니다. Windows의 GPU owned stage629.062s와 CPU audit151.750s는 구분되지만 GPU guard/checkpoint/모델 연산의 독립 시간은 없다. 첫 LAB 보고서의 사후 publication 복구 비용도 별도다. 동일 기간·동일 작업 혼잡도의 반복 실험이 아니므로 일반적인 속도 우위를 증명하지 않는다. 관측된 durable 비율에서는 LAB 속도 이득이 없었다.

이번 실제 guardian은 memory PSI full avg10 **.54 > 고정.5** 때문에 우리 작업을 먼저 중단했다. 당시 host available78,218,272,768B가 있어도 PSI 보호 조건을 무효화하지 않는다. 누가 압력을 일으켰는지는 이 보고서로 알 수 없으며 한 번의 사건으로 지속 혼잡을 단정하지 않는다. 다른 LAB GPU를 고르는 것만으로 host-wide 압력이 해결되지도 않는다. 기존 실패370.211s·원장·800 proof와 아직 미완료인 runtime post-audit를 그대로 보존한다.

## 권고

1. 진행 중인 **별도 protected CPU819 복구 한 번**으로 정확한 latest publication·전체 payload/ENV/TRAIN·failure/numeric/prev/named closure·소유 정리를 검증한다. 실제 자격이 생기면 같은 run의 비용·복구 링크로819를 이어받고, 미자격이면 원인을 보류한다. 새 원장이나 학습 초기화는 없다.
2. **완료 backend는 Windows를 우선 검토**한다. LAB가 더 빠르다는 실제 근거는 없고 host-pressure 중단이 있었다. 다만 Windows V8은 현재819 실행 경로가 아니다. 원 Windows7행에서는 `latest_from_ledger()`가700을 반환하고 `backend_current()`가 source-report/payload/progress를 exact 비교하므로800/819 current tip과 불일치하면 닫힌다. 단순 backend 선택 변경이나 오래된700 재개는 금지다.
3. Windows로 옮기려면819 qualified CPU proof→고정 읽기 전용 전송→전체 optimizer/RNG/state 및 runtime binding 이행→동일 장부/새 LAB 비용 lineage를 검증하는 좁은 successor가 필요하다. 실제 입력 SHA·상태 동등성·기존 두 잠금·선택 backend/CAS·소유 정리를 유지한다. 이 source/receipt 연결과 **fresh local admission**이 닫혀야 한다. V8의 기존9512MiB admission/live4096MiB·CPU4/Job12GiB를 낮추지 않는다.
4. 전환 준비가 길어지면 **fresh LAB host clearance가 실제 통과할 때만** 기존 보호 재개 경로를 쓰는 것이 최소 구현 경로다. 현재 압력/관측 unknown이면 LAB 재개를 보류한다. 같은 실패의 무근거 재시도나 PSI 한도 완화는 하지 않는다. 두 backend를 같은 TRAIN에 동시 실행하지 않는다.

819가 자격을 갖춘다는 가정에서 남은1701 updates에 과거 전체 시도 비율을 단순 대입하면 LAB 약8.18h /Windows 약7.40h, 차이는 약46.8분이다. **예측·보장·한도가 아닌 의사결정 참고 산술**이다. 현재 작업 혼잡, 데이터 순서, checkpoint/audit 빈도와 재중단은 달라질 수 있다. Windows 전환 구현·전송·검증·입장 대기를 합쳐 이 차이보다 크게 소모하면 기존 속도만으로 전환 이득을 주장할 수 없다. 과거450 전송205.313s+CPU migration371.671s=576.984s는 약9.62분의 실제 참고 비용일 뿐,819의 준비 완료나 동일 비용 보장이 아니다. 기존 LAB return580.757s도 이미 쓴 별도 일회 비용으로 남긴다.

## 819 DEV는 최종40epoch 평가를 대신하지 않는다

기존 final DEV admission은2520 updates /39920 exposures /cursor40,0와 완료·정리·idle current-tip proof를 요구한다.819는 예정 updates의32.5%이며 이 gate를 통과하지 못한다. 지금은 고정40epoch를 끝내는 경로를 우선하고819 DEV를 추가하지 않는 것을 권고한다. 아직 잘못된 라벨·수치 붕괴 같은 구체적인 진단 필요가 이 중단에서 확인된 것은 아니다.

별도819 학습 곡선 진단을 선택하더라도 먼저 checkpoint 자격과 새로운 진단 전용 admission을 검토해야 한다. 동일175 전체·clean157 파생·scorer/GT/threshold는 그대로이고, 추가 노출·비용을 기록한다. 이는40epoch 성능, 최종 후보 선택, 학습 지속의 무의미함, 운영 자격을 대신하지 않는다. 기존 final gate를819로 낮추는 변경은 제안하지 않는다.

원본 핀·정확한 산술·소스 줄 근거: [독립 QA](../qa-output/dfine-backend-after-host-pressure-2026-10-16.json). 실제 새 자격·소요 시간·현재 자원 상태는 모두 미확인이다.
