# 7B 정상 bank 제품 query · 실제 1사진 파일럿

개발 주력7B의 선정 후 첫 실제 query 경로를 검증했다. 기존 Casting512 정상 REF32 bank512MiB와 CAL64 MAX 기준0.1622229814529419를 그대로 재사용했고, REF·CAL 재추론은0회다. 기존 고정 입력 목록의 첫 DEV 사진을 새 출력 확인 전에 지정해 한 번만 forward했다. 새 성능 평가·전체 모델 재평가가 아니다.

- 실제 run `00000000-0000-4000-8000-96c884a3bc4b`, native512/grid32, query1회·optimizer 갱신0.
- 실제 점수0.22899341583251953, 기준을 엄격히 초과해 이상 의심으로 판정했다. 점수는 불량 확률이 아니다.
- 보존된 같은 입력의 점수·판정·전체32×32 지도와 정확히 일치했다. 최대 절대 오차0, 모델/가중치 identity와 정상 bank·보정값의 일치를 확인했다.
- 부모 wall81.922초에는 모델 적재·연구실 quiet 보호·종료 정리가 포함된다. 순수 추론 속도나 완성 제품의 지연시간으로 쓰지 않는다.
- 새 전송은 query 사진172,914바이트와 작은 source/metadata뿐이다. bank512MiB·모델 가중치·환경을 다시 전송하거나 전체 해시하지 않았다.

## 검증 범위

공식 offline7B/BF16·FP32 정규화/정확 최근접 거리·원 bank/cut/전처리를 유지했다. bank는 원 종료 영수증의 identity와 동일한 read-only FD/memmap으로 열어 시작·종료 identity를 검증했다. 검토한20개 소스/metadata 바이트는 동결됐으며 새 버전에서만 변경한다. 이 집합에 포함된 `configs/comparison/development-focus-v3.json`도 선정 당시 스냅샷으로 보존한다.

지정 GPU3·CPU4·기존 공유 보호에서 실행했으며 UID·시작 시각·cwd·PGID·cgroup과 두 번의 postexit audit로 우리 프로세스·GPU 잔여 점유0을 확인했다. 타인 작업을 종료하거나 자원을 빼앗지 않았다. 원시 보고서는 [실제 실행](../qa-output/dino-7B-casting-product-query-v1/00000000-0000-4000-8000-96c884a3bc4b.json), [정상 bank query 검증](../qa-output/dino-7B-casting-product-query-v1/Root-query-qualification-v1.json), SHA `2c7a6b79612df67e1344c78ee60477df5444cf9d7192f6d7edb1bbc83f6795bf`이다.

## 현재 기능과 다음 연결

이는 **현재 개발 작업공간의 고정 한 사진 query CLI**다. 임의 업로드를 받는 운영 broker·ROI crop engine·7B API·화면 연결은 아직 완료하지 않았다. 기존 R18 실제 제품·ROI·KO/VI·보고서·배포물은 보존한다. 현재 API/UI에7B가 동작한다고 표시하지 않는다. 유형 분류·확률 보정·공장 성능도 산출하지 않았다.

다음은 새 버전의 서버 소유 입력 broker로 canonical512 입력을 만들고 실제 crop/전체화면 역할을 분명히 고정해, 실제 실행 영수증을 검증한 결과만 기존 API·보고서에 연결하는 최소 경로다. 초기에는 확인한 native512/전체화면 프로필만 연결하며 임의 ROI 크기의 성능을 추정하지 않는다. 같은 고정 query를 반복하거나 범용 복구/스케줄러 완성을 선행 조건으로 늘리지 않는다.

## 보존 명령

아래 명령은 이미 실행·검증된 이 파일럿의 이력이다. 같은 prepared session을 다시 기동하지 않는다. 필요한 runtime/QA·자격정보·검증 환경은 Git에 포함하지 않으므로 clone만으로 실행할 수 없다.

```text
.venv/Scripts/python.exe -B tools/run-lab-dinov3-7b-casting-product-query-v1.py --freeze qa-output/dino-7B-casting-product-query-v1/source-freeze-v1.json --prepare
.venv/Scripts/python.exe -B tools/run-lab-dinov3-7b-casting-product-query-v1.py --freeze qa-output/dino-7B-casting-product-query-v1/source-freeze-v1.json --execute
```
