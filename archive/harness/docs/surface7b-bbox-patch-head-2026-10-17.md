# Surface7B 원 bbox 감독 patch head 제한 실험

## 완료 후속 · Surface TRAIN-only hard-negative 한 변경 완료·미채택

같은 원 CAL64/DEV32(불량12·정상20)·원20 instance bbox에서 TRAIN 정상 선택만 바꾼 새 head200은 **TP0/FN12/FP0/TN20**, AUROC0.3541667이다. 정상 CAL64의 MAX logit11.434375762939453·strict `>`를 적용했고 DEV로 cut이나 checkpoint를 고르지 않았다. IoU≥0.5·1:1 매칭의 native200/common5 모두 위치0/20·예측0이며 박스 정밀도는 미산출이다. 원 감독 head의 TP1/FN11/FP0/TN20·예측1·위치0/20보다 불량 미검출이 늘어 이 변경은 채택하지 않고 같은 설정의 추가예산을 중단한다. 원95%검출/2%오탐·위치90%/90%·지원유형F1.90과 사전 추가예산 기준을 낮추지 않는다.

한 변경은 기존 TRAIN 정상 REF32 bank의 사진별4096행 중 보존 head200 logit 상위512행(동점 원행순) 선택뿐이다. 원REF의 역할·노출을 보존한 HEAD_TRAIN alias이며 CAL/DEV는 학습에 넣지 않았다. 기존 양성2795·crop음성14080·선택정상16384행과 원TRAIN 통계·seed20261017을 유지해 로컬 CPU에서 새 Linear/AdamW를 실제200회 갱신했다. 새 optimizer/RNG의 별도 run이며 원 연구실 부분학습의 실제 갱신수 unknown을 재개나0회로 바꾸지 않는다. weight/bias 각200step·각 양/음성51200 draw·50/100/200 저장물·노출/optimizer/RNG·전후 상태SHA·5.438초와 소유CPU잔여0을 확인했다.

원 eval v2의 CPU-maintenance180초 보호중단에서 저장된 CAL438지도를 재사용하고 새 tail v4가 나머지 CAL138+DEV288=426개만185.812초에 평가해864개를 완성했다. 새7B 적재/특징forward·head학습0회이며 원실제·누적 평가호출 정확수는 unknown, 저장438하한과 새426·고유864 coverage를 구분한다. 원 실패·부분비용·원지도 job/path/SHA는 그대로다. 두 소유부재·source-post·SSHclose 뒤 원GT CPU채점을 마쳤다. 첫 CPU v4/v5는 qualified Windows checkpoint에 POSIX suffix를 요구해 GT채점 전에 멈췄고, 새 v6는 분리 namespace의 해당 한 조건만 `Path.name`으로 고쳐 같은 GT/수학을 유지했다. 모델·optimizer·임계값 탐색은0회이며 최종 CPU6.86초·정리0을 확인했다.

Casting TRAIN256의 실제 제품은 보존한다. 독립 Casting A512를 완료한 같은 노출 DEV의 이미지 결과는 기존32 16/0/0/16·추가128 64/0/0/64이며, 위 Surface 실패 범위와 평균해 약점을 숨기지 않는다. A는 새256 GPUforward214.703초·fresh CPUhead200 4.833초·두 소유정리/CPU잔여0으로 완료했지만 위치·유형·실제공장 자격이나 기존제품 자동교체를 뜻하지 않는다. 제품 자동교체·Surface 지원 승격·계열 상한·독립FINAL/공장 자격을 주장하지 않는다. 공유v2/357장 구성은 같아 사진 재업로드0이다. [실험·실패·원결과 보존](surface7b-bbox-patch-head-2026-10-17.md).

아래 이전 CURRENT와 준비/실행 문구는 당시 기록이며 이 완료 결과가 우선한다.

### 후속 원영수증 · 실행 산출물은 Git에 포함하지 않음

- 최종 같은GT 채점: `qa-output/surface7b-hardnegative-eval864-v1/Root-score-local-head-v6.json`, SHA `d8747218d51d6642a23a7593b1116867f17a16dfd1deb312da2777d3275268d8`.
- 실제 tail426 부모: `qa-output/surface7b-hardnegative-eval864-v1/00000000-0000-4000-8000-c4d8177a7275.json`, SHA `e658838987624d88f381311210af5204efd544bcd57e058e8f2334d782946538`.
- 로컬 fresh200 종료: `runtime/surface7b-hardnegative-local-head-v1/fresh200-00000000-0000-4000-8000-6c901ecd5576/completion-v1.json`, SHA `f6b47bb857bfd4388e2d732fa8a2cb17056d6d88f3a3fc20fc8292bfbb1fd79c`.
- 원438지도 prefix: `qa-output/surface7b-hardnegative-eval864-v1/preserved-prefix438-v1.json`, SHA `b50621dd1f0ac7f65e2aa0d67d7e44a699062d7076eb23023059d424e420b319`.
- 최종 CPU 종료: `qa-output/surface7b-hardnegative-eval864-v1/actual-CPU-score-v6/completion-v1.json`, SHA `0889fde7d57ebe003ba45a460bb2cb50640e4a33a7d6f94030d71455039b2bc6`.

원평가를 다시 실행하거나 raw54GiB cache를 전송하지 않았다. 기존 선택·기존 지도·정상bank·체크포인트·원 실패/비용·노출과 모든 최고 저장물을 보존한다. 현재 미채택 결정은 이 한 레시피에 대한 것으로 다른 조건이나 모델 계열의 이론적 상한이 아니다.

## 완료 결과 · 같은 노출 DEV32·원20 instance bbox

원 TRAIN43장·56bbox에서 만든55개 native1024 crop과 정상 REF bank의 명시적 HEAD_TRAIN alias로 학습한 CPU head200을 유지했다. 원 CAL64 정상만의 MAX logit23.443336486816406과 strict `>` 판정으로 같은 DEV32(불량12·정상20)를 채점한 결과는 **TP1/FN11/FP0/TN20**, 검출1/12(8.33%)·정상 오탐0/20·AUROC0.7541667이다. 정상참조 방식의 기존0/12와 감독 학습 후1/12는 적응 조건이 다르며 원결과를 대체하지 않는다.

원20 instance bbox·IoU≥0.5·최대 1:1 매칭을 유지했다. 연결 성분은 예측 지도에서만 만들었고 GT로 발명하지 않았다. common5와 native200 모두 일치0/20·예측1개·정밀도0/1·truncation0이다. semantic GT/픽셀 성능·지원 유형 성능·확률은 산출하지 않았다. 원95%검출/2%오탐·위치 검출/정밀도90% 목표는 미달이다. 사전에 고정한 TP≥8/12·FP0/20·위치≥10/20·정밀도≥0.5 추가예산 기준도 미달하여 같은 설정의 추가 학습·bank 확대·cut sweep을 연장하지 않는다. 이는 이 설정의 개발 결과이며 모델 계열 상한·공장 성능을 뜻하지 않는다.

## 실행·실패·채점 영수증의 구분

원 job `00000000-0000-4000-8000-93e8c11707ba`은 monitor-gap 보호중단의 failed 상태와 실제 CPUhead200·50/100/200·optimizer/RNG/노출 원장, 저장 TRAIN55/CAL484=539회 하한을 보존했다. 새 tail job `00000000-0000-4000-8000-40fcadb8a89d`는 같은 head/통계와 원 CAL/DEV를 유지해 누락 CAL92+DEV288=380회만 계산했다. 새 head/backbone optimizer·정상bank 재계산0회이며 고유저장 coverage919회다. 원실행의 미저장/in-flight 호출은 unknown이므로 원실제·누적호출 정확수도 unknown이다. 새 parent1052.984초·worker1019.348초와 원 failed1392.734초를 분리한다.

새 worker는380회와 완전한96사진×9타일 지도864개를 마쳤다. 새 parent는 지도380개+보존484개를 닫은 후 마지막 선택적 cache identity probe에서 `cuda_smoke_fixed_remote_probe_failed`로 failed가 됐다. 두 소유/GPU부재·source-post·SSHclose는 true이며 원 부모/worker/오류를 성공으로 고쳐 쓰지 않았다. 인라인 constants226940바이트를 `python -c` 단일 인자로 보낸 경로가 원인일 가능성은 있지만 원 stderr가 없어 확정하지 않는다.

별도 1회 종료 후 metadata 점검은 새380개 cache의 exact stat 일치·불일치0·payload read0·fresh full SHA0을 확인했다. 보존484개 cache의 현재 재사용 자격은 별도이며 전체54GiB를 새로 읽거나 다운로드하지 않았다. 지도 SHA·원head·GT·정리 검증은 이 선택적 rawcache 자격과 분리한 CPU scorer에서 수행했다. CPU 후속은 추가 모델/optimizer/SSH0회·exit0·source-post true·private Job잔여0으로 끝났다.

로컬 원영수증은 다음과 같다. 실행 산출물·특징·모델·원사진은 Git 게시 대상이 아니다.

- 원 실패: `qa-output/surface7b-bbox-patch-head-v1/00000000-0000-4000-8000-93e8c11707ba.json`, SHA `031470fe00268f71415ee26099bec71da61143922abe1a529422717581e842c4`.
- 새 부모 failed: `qa-output/surface7b-patch-head-tail380-v1/00000000-0000-4000-8000-40fcadb8a89d.json`, SHA `f0c25ab4461a508566c4102aa72a8151c8722c332bd4e6da8a31fad4b08822bd`; 완료 worker SHA `eb94db6208c948436a13902b5f9fff1abb9f750aac0904328f0329a705a2c092`.
- 별도 postexit metadata: `qa-output/surface7b-patch-head-tail380-v1/postexit-cache-identity-supplement-v1.json`, SHA `5ede6a4be2ef928f6fcddac9458908d535e7308b309f67d730d3734a6b6b08c7`.
- 동일 조건 채점: `qa-output/surface7b-patch-head-tail380-v1/Root-score-v2.json`, SHA `ec36c4c86c4ed0286da4898bd7147cdfe7fcb2eceb1ddbc9e76322498bdb31cc`; 별도 CPU21핀 SHA `609ac9e7183797bc37f7420f6d15901f7941dbcafeaef1012099bf25cb56c289`.
- CPU 종료: `qa-output/surface7b-patch-head-tail380-v1/actual-CPU-postexit-score-v3/completion-v3.json`, SHA `80454763e917479c71a245838b94b060e2ff3b946be4abd9a009f3dc9814b864`.

Casting의 검증된 결과·제품 경로와 R18/정상참조 제품·기존 최고저장물은 보존하고 Surface를 지원 범위에 자동 추가하지 않는다. 사진/GT/분할/공유v2 구성의 변경은 없고 노출 DEV를 미사용 FINAL로 바꾸지 않는다.

## 다음 한 변경 · 준비만, 새 학습0

다음 제한 개선은 TRAIN 정상 REF32 bank에서 기존 head200 점수의 상위512행/사진을 고르는 hard-negative 선택 한 가지만 사전 고정해 준비한다. 원 사진 수·양성/crop음성·표준화·seed·fresh200step·CAL64/DEV32·원20GT는 유지하고 보존 특징을 재사용해 새 backboneforward0을 목표로 한다. 실제 새 학습은 아직0이며 이 준비를 개선 완료로 쓰지 않는다. 원 CAL의 높은 점수는 외곽에만 한정되지 않았고 불량12장 중9장의 최대점 위치는 원GT 안이었으나 cut을 넘은 사진은1장이었다. 이 진단은 다음 TRAIN-only 선택 원인을 검토하는 개발 근거이며 DEV로 cut이나 정답을 바꾸지 않는다.

## 이전 게시 당시 실행 현황 · 이력 보존

현재 원919회 job은monitor-gap보호중단·failed이며두소유/GPU정리/source-post/SSHclose를확인했다. TRAIN55/CAL484의저장고유539회하한과실제CPUhead200·상태변화·50/100/200/원장을보존한다. DEV0·원실제forward정확수/미저장/inflightunknown이므로성능을아직채점하지않고0점으로쓰지않는다. 원parent의optimizer0placeholder와보존trainer의실제200을구분한다. 20:52:42KST에GPU3/CPU4/private40GiB의새job`00000000-0000-4000-8000-40fcadb8a89d`로실제시작했다. 보존head200/539회는재사용하고새optimizer0·누락CAL92+DEV288=380회만계산하며아직성능완료가아니다. 새guard는active scheduling간격만최대2초로분리하고실제kernel자원capture시간/관측age는0.5초·PSI/정확소유/QUIET/STOP/lease/정리2회는유지했다. 아래시작/초기관측문단은원당시이력이다.

기존 선정7B 정상참조의 SoliDAIR 고정DEV32 결과 TP0/FN12/FP0/TN20·원bbox0/20은 완료·보존한다. 이를 모델 계열의 상한으로 단정하지 않고 정상 거리 MAX 점수가 정상 변동에 지배되고 원GT 안의 점수가 cut 아래였다는 한 원인만 확인한다. 변경은 같은 동결 공식7B 특징에 원 TRAIN bbox의 약한 감독을 추가하는 CPU Linear patch head 하나다. 새 semantic GT·불량 세부유형·확률을 만들지 않는다.

## 출력 전 고정한 입력·학습·평가

원 TRAIN43장·class0 bbox56개로 원해상도2448×2048의 bbox 중심을16픽셀 격자에 맞춘 native1024 crop을 만들고 같은 사진/좌표를 중복 제거해55개를 고정했다. resize·회전·원본 수정 없이 무손실 PNG55개만 새로 준비했으며56개 원bbox 모두가 최소 한 crop에 완전히 들어간다. patch 중심이 원bbox 안인2,795개를 양성 약한 감독으로 사용하고, 원bbox와 면적으로 교차하지 않는 crop별 SHA선택256개×55=14,080개를 음성으로 삼는다. 이는 원bbox에서 유도한 TRAIN 라벨이며 semantic mask 정답이 아니다.

기존 REF32 정상 bank 2GiB의 사진별4096행 중512개를 값과 무관한 SHA규칙으로 선택해16,384행의 **HEAD_TRAIN_NORMAL_ADAPTATION** 역할을 새로 명시했다. 원 REF역할·노출 이력·bank bytes/선택 정책은 그대로 보존한다. 총 TRAIN33,259행은 고정CPU Linear4096→1·AdamW200회·배치 양성256/정상256·seed20261017·TRAIN평균/모집단표준편차만 사용한다. 실제 weight/bias 갱신과 전후SHA·200step draw/optimizer원장·원사진/원GT 노출·50/100/200 checkpoint/optimizer/RNG가 있어야 학습 완료로 인정한다. 정상 bank 등록·backbone 추론을 학습으로 부르지 않는다.

같은 원 CAL64·DEV32(불량12/정상20)와 native1024 타일9개(원 x=0/820/1424,y=0/820/1024)를 유지한다. 전체 유한 예산은 TRAIN55+CAL576+DEV288=919forward·REF재추론0·backbone optimizer0·CPU head200이다. 첫8회도 이55회에 포함되며 별도 probe를 추가하지 않는다. 최종200회만 쓰고 정상CAL64의 사진별 모든타일 logit MAX의 최댓값·strict `>`로 새 정책을 보정한다. DEV를 TRAIN이나 보정에 넣지 않고 checkpoint/해상도/cut sweep도 하지 않는다.

원DEV20개 instance bbox·IoU≥0.5 최대-cardinality 1:1 매칭·native200/common5 cap과 raw truncation count를 유지한다. 예측은 같은 native16 patch 사각형의8-connected MAX합집합이며 NMS/형태학/크기탐색이 없다. 새 logit은 음수나2초과가 가능하므로 원 geometry파일을 보존한 분리 namespace에서 scalar검증만 finite signed logit으로 바꾼다. 좌표·연결·정렬·strict cut·cap·GT매칭 바이트는 유지한다. 실제 완료/정리·919coverage·200갱신·864원지도·CALonlycut이 확인되지 않으면 성능을 채점하지 않고 오류·부분비용을 보존한다.

## 원 실행 시작·초기 관측과 보호 · 당시 기록

Root가 source19핀·별도 CPU scoring overlay를 동결하고 준비를 마친 뒤 실제 job `00000000-0000-4000-8000-93e8c11707ba`을 **2026-10-17 20:10:29 KST**에 연구실 GPU3에서 시작했다. CPU4·MemoryHigh/Max40/40GiB·host reserve32GiB·입장 가용RAM72GiB·PSI full avg10≤0.5%·정확UID/시작/cwd/PGID/cgroup·QUIET/lease/STOP를 유지한다. 타인 영향 가능성은 우리 작업부터 중단·정리하며 임의의 정상 wall cutoff로 계산을 자르지 않는다. 현재는 실행 중이며919회·head200·성능 완료를 주장하지 않는다. 실제 소유·진도·ETA는 원 run locator와 관측 영수증을 우선한다.

20:13:37 KST의 고정 관측은 TRAIN55/55 특징 저장·정확 소유 일치이며 CPU head200·CAL/DEV는 아직 완료 확인 전이다. 가용RAM74.58GiB·host/own PSI0·우리 GPU13,754MiB·cgroup current3.096GiB/peak14.976GiB·high/max/OOM 이벤트0이었다. TRAIN55 간격평균2.067초/회에서 추정한 잔여35–50분은 CAL/DEV의64MiB 타일cache 기록·CPUlogit 속도를 아직 측정하지 않은 조건부 계획이며 확정 완료시각이나 중단 기준이 아니다. 로컬 `qa-output/surface7b-bbox-patch-head-v1/readonly-first8-progress-summary-v1.json`(SHA `ed08c29546f4690e4dbe51898c0dea4d0b7c44bd453ec8f6b6b6552af06e3e76`) 이후의 상태는 원 run locator를 우선한다.

원 CAL/DEV사진96개는 원 디렉터리의 O_RDONLY|NOFOLLOW descriptor를 정확SHA/bytes 확인해 새 private job으로 서버 내 복사하고 원 nlink/mtime을 보존한다. 네트워크는 새55개 TRAIN crop 약38.50MB만 전송한다. 원 normalbank는 retainedFD/stat8필드로 재사용하고2GiB를 다시 만들거나 새 fullSHA를 주장하지 않는다. CAL/DEV 전체 특징54GiB는 새 private 서버 cache와 타일별SHA/정확stat을 보존해 후속 head 실험에 재사용할 수 있게 하며 대용량 다운로드·게시를 하지 않는다. 입장 여유디스크120GiB·계속64GiB 예비를 확인하고 새 own outputFD의DONTNEED는 조언일 뿐 실제RAM회수 보장이 아니다.

같은 회차 경로는 기존 parent 실행→자연 종료·두 소유/GPU정리·source-post/SSHclose→별도 CPUoverlay scorer v2→소유CPU정리/source-post다. 원GPU19freeze·준비물·첫 scorer v1을 변경하지 않고 새CPUoverlay가 original GPUfreeze JSON/self/oldmath/원GT/코호트를 함께 핀한다. 같은 경로 pin의SHA/bytes충돌은 거절하고GPU원pin을 덮어쓰지 않는다. 입력/실행/CPUhelper focused15, signed domain10, CPUoverlay7, once연결13개 검증은 유효 범위에서 재사용하며 실제모델 완료와 구분한다.

고정 추가 검토 기준은 TP≥8/12·FP0/20·원bbox≥10/20일치·native 박스정밀도≥0.5일 때 같은 저장특징을 이용한 제한 head 예산 한 번을 검토하는 것이다. 이는95%검출/2%오탐·bbox검출/정밀도90%·지원유형F1.90의 제품 목표를 낮추거나 통과로 바꾸지 않는다. 미완료/실행실패는 성능0이 아니고 명확한 개선 근거 없는 동일 설정은 반복하지 않는다. 기존R18/7B제품·원정상참조·모든최고저장물·비용/실패/노출은 보존한다.

검토된 소스는 `tools/lab-dinov3-7b-surface-patch-head-v1.py`, `tools/run-lab-dinov3-7b-surface-patch-head-v1.py`, `mnc_harness/dinov3_7b_surface_patch_head_guard_v1.py`, `mnc_harness/surface7b_patch_head_cpu_v1.py`, `configs/comparison/surface7b-bbox-patch-head-v1.plan.json`이다. 실제 원장은 `runtime/surface7b-bbox-patch-head-v1/run.json`·로컬 `qa-output/surface7b-bbox-patch-head-v1/`이다. GPU 원freeze SHA `eed5f8c5a14642c93d9e18a512b68f795ec6fdbd57acb53a0ac6359c4efe4746`를 보존하고 clone만으로 임의 기동하지 않는다. 이 실험은 노출DEV 개발 성능 개선이며 실제 공장/전제품·운영 자격이나 제품 모델 자동교체가 아니다.
