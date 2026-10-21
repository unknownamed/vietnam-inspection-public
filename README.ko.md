# M&C 검사 하네스 · final009

## 바로 다운로드

- **[제출용 ZIP 다운로드 · 2.64 MB](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/mnc-submission-final009.zip)**
- **[발표자료 ZIP 다운로드 · 1.25 GB](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/mnc-presentation-final009.zip)**

### 보고서 PDF 원본 바로 다운로드

**[한국어 PDF](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/MNC-demo-R1-ko.pdf)** · **[English PDF](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/MNC-demo-R1-en.pdf)** · **[Tiếng Việt PDF](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/MNC-demo-R1-vi.pdf)**

최종 시연 촬영에 대응하는 R1 저장본이며 각 2페이지입니다. 이미 검수한 원본을 그대로 제공합니다. 시연 예시와 실제 모델 검사를 구분합니다. [보고서 설명](REPORTS.md)

비공개 저장소 접근 권한이 있는 GitHub 계정으로 로그인한 상태에서 누르세요. 원본 ZIP 그대로 다운로드합니다.

[English](README.en.md) · [Tiếng Việt](README.vi.md) · [언어 선택](README.md)

![M&C inspection demo](media/overview.gif)

공개 사진 선택부터 ROI 편집·확정, 시연 결과, 보고서 편집·차수 저장, PDF까지 이어지는 독립 **DEMO009**입니다. 위 대표 GIF는 영어 전체 녹화의 저해상도 5fps 미리보기입니다. 원 전체 시간을 유지하며 장면 절단·가속·오버레이가 없습니다.

[한국어 전체 영상](media/ko/demo.mp4) · [베트남어 전체 영상](media/vi/demo.mp4) · [영어 전체 영상](media/en/demo.mp4)

## 다운로드와 시작

[final009 Release](https://github.com/unknownamed/mnc-inspection-showcase/releases/tag/final009)에서 `mnc-submission-final009.zip`(2,635,724바이트)과 `mnc-presentation-final009.zip`(1,252,955,012바이트)을 받습니다. 원 제출/발표 ZIP의 이름만 영어로 제공하며 내부 바이트는 고정본 그대로입니다. 실제 자산 게시 상태는 Release 목록을 확인하세요.

1. 제출 ZIP을 새 폴더에 압축 해제합니다.
2. Windows에서 `Start.cmd`를 실행하거나 PowerShell에서 `./Start.ps1 -CheckOnly`로 14 DEMO 자산의 파일 핀·상대 의존성을 검사합니다. 기본 시작은 `demo/demo.html`의 로컬 파일 열기입니다.
3. 공개 샘플 선택 → 품목/공정/작업자 입력 → ROI 자동제안(시연) → 부위 선택·이동·모서리/변 크기·숫자·1px/키보드 조정 → 부위 저장 → 명시적 확정 → 시연 검사 → 결과·의견 → 보고서 새 차수 저장/재열람 → PDF 내보내기를 따릅니다.
4. 새 사진/ROI 편집은 현재 확정·결과를 무효화하며 과거 저장 보고서는 보존합니다. 화면 닫기는 정상 모델·서비스를 종료하지 않습니다.

**검증의 구분:** 파일/핀 CheckOnly와 새 폴더 추출을 확인했고, 같은 추출본 14자산을 읽기 전용 로컬 HTTP에서 KO/VI/EN으로 실제 조작·녹화했습니다. 에이전트 브라우저의 직접 `file://` 탐색은 URL 정책으로 차단됐습니다. 따라서 새 PC의 GUI 초기 실행·백엔드 설치까지 통과했다고 주장하지 않습니다. ZIP 안 README/PACKAGE-SCOPE는 동결 준비시점 원문이며 이후 실제 검수 범위는 이 안내가 보충합니다.

## 우리 하네스와 실제 모델의 관계

실제 제품 경로는 **사진·기준/ROI 차수 → 명시적 확정 → 기존 모델/원 결과 → 근거·요약 → 제품 Codex 문안 → 사실/차수 검증 → 저장 보고서/PDF**를 연결합니다. 저장소에는 이 API·ROI·위임·소유/격리·근거·보고서 소스가 있으며, 모든 과거 버전을 동시에 실행하라는 뜻이 아닙니다. 제품 Codex 연결 소스의 포함만으로 이번 DEMO가 Codex나 GPU를 호출했다고 주장하지 않습니다.

DEMO009는 별도 메모리 상태와 준비 예시를 쓰며 모델·API·Codex를 호출하지 않습니다. 예시 유형·가능 원인·조치는 실제 공정 사실/불량 정답/확률/성능이 아닙니다. 실제 AMF/ANMF·원정밀도 7B 경로와 운영 이력을 덮어쓰지 않습니다. Thread는 기존 저장 R1을 재사용했으며 신규 상주 추론은 보류·미검증입니다.

`Start-Live.cmd`는 이미 준비된 호스트의 기존 008 로컬 UI에 연결하는 선택 진입점입니다. 모델·head·bank·가상환경·인증·등록·원장·GPU/원격 호스트는 포함하지 않으며, 다른 PC에서 소스만으로 실제 검사를 재현하는 설치기가 아닙니다. 과거 공개 HTTPS 시연은 종료되어 현재 사용 진입점이 아닙니다. 저장소/Release는 로컬 제품·자료 공유용입니다.

## 검수·영상·PDF

3언어 모두 같은009의 홈→ROI→시연 결과→저장 보고서→다운로드 PDF 뷰어까지 연속 녹화했습니다. 마지막 뷰어 장면은 2페이지 중 1페이지이며 각 PDF의 두 페이지는 별도 육안 검토했습니다. 전체 MP4/GIF/PNG 디코딩·시간/PNG SHA 검증과 ZIP 모든 파일 CRC·SHA 검증을 완료했습니다. 모든 PNG 육안검토나 native blob 뷰어 DOM 자동검증은 주장하지 않습니다.

| 언어 | 원 PNG/MP4 프레임 | 원 시간 | 전체 GIF |
|---|---:|---:|---|
| KO | 521 | 88.694s | 521프레임 / 88.700s |
| VI | 419 | 44.233333s | 10fps 442프레임 / 44.230s |
| EN | 379 | 39.366667s | 10fps 394프레임 / 39.370s |

원 크기는 1898×1188입니다. MP4는 손실 압축, GIF는 256색·시간 양자화가 있습니다. VI/EN GIF는 전체 시간을 샘플링하므로 원 프레임 유지·복제·선택이 있으며 모든 원 프레임은 MP4/PNG에 보존됩니다. 실패 중간 GIF·내부 로그는 제외했습니다.

[KO PDF](media/ko/report-R1.pdf) · [VI PDF](media/vi/report-R1.pdf) · [EN PDF](media/en/report-R1.pdf). 전체 단일 GIF와 1,319 PNG는 발표 ZIP에 있습니다. 정확한 파일별 역할/원 PTS는 [전체 파일 목록](FILES.ko.md), 출처 SHA 연결은 [FILE-MANIFEST.json](FILE-MANIFEST.json)을 보세요.

## 모델 성능 지표

### 실측 성능과 학습 추이

![보존된 개발 평가 성능](docs/charts/performance.png)

![실제 TRAIN 학습 손실](docs/charts/training-progress.png)

| 평가 경로 | 불량 검출 | 정상 오탐 | 조건부 유형 macro F1 |
|---|---:|---:|---:|
| Surface GTweighted200 · 노출 DEV32 | 3/12 · 25% | 0/20 · 0% | 미측정 |
| Team AMF · 원판정 1,056장 | 306/477 · 64.15% | 20/579 · 3.45% | 미측정 |
| Team ANMF · 원판정 983장 | 145/447 · 32.44% | 3/536 · 0.56% | 미측정 |
| Casting A512 · 노출 DEV160 | 80/80 · 100% | 0/80 · 0% | 미측정 |
| Thread T7 · 정답 ROI 27개 | 해당 없음 | 해당 없음 | 0.961039 · 정답 ROI 조건부 |

서로 다른 평가 범위의 보존된 개발 결과이며, 현재 상주 모델의 동일 바이트 성능 인증이나 공장 자격은 아닙니다. 목표선과 실측을 구분했습니다. 학습 그래프는 두 독립 실행의 실제 200단계 **TRAIN 손실**이며, 중간 체크포인트의 DEV 성능은 미측정입니다. 손실 감소를 검출률 상승으로 해석하지 않습니다. Thread F1은 정답 ROI 조건부이며 종단 성능과 다릅니다. 원 지표·표본 수·한계와 원판정/반올림 차이는 [상세 지표](docs/METRICS.ko.md)에 있습니다.


모델·품목·분할·GT·분모별 근거는 [모델 성능과 한계](docs/METRICS.ko.md)를 확인하세요. 이 DEMO 녹화는 새 성능 평가가 아니며 숫자를 만들어 채우지 않습니다. 이미지 판정, 조건부 유형, 검출부터의 유형, semantic/instance 위치 지표를 혼합하지 않습니다. 미측정은 미측정으로 둡니다.

## 폴더 구조

```text
README.md / README.ko.md / README.en.md / README.vi.md
FILES.ko.md / FILES.en.md / FILES.vi.md
FILE-MANIFEST.json       # 제출299 + 원복사 미리보기9의 출처/SHA
submission/              # 제출 ZIP 내부299파일 그대로
  Start.cmd / Start.ps1
  Start-Live.cmd / Start-Live.ps1
  demo/                  # 독립 DEMO009
  source/                # 하네스·ROI·보고서 실제 소스
  source-templates/      # 호스트 참조 제거/치환 템플릿
  samples/               # 공개 샘플·출처·라이선스
media/overview.gif        # 영어 전체시간 5fps 저해상도 미리보기
media/{ko,vi,en}/         # demo.mp4 / report-R1.pdf / preview.png
docs/                   # METRICS.ko/en/vi.md, data/, charts/
tools/render_charts.py    # aggregate JSON -> static PNG/SVG
CHARTS.md                # chart interpretation / reproduction
Release final009         # 원 제출 ZIP + 전체 발표 ZIP
```

공개 사진은 SoliDAIR, Panagiota Moraiti·Panagiotis Mavridis(2026), [원출처](https://zenodo.org/records/20644228), CC BY-SA 4.0입니다. 800×680 비율 유지/검정 여백 변환·시연 ROI/보고서 표시가 포함됩니다. 출처·변경·이용조건은 `submission/samples/`와 발표 ZIP `public-sample/`에 있습니다. M&C 공식 브랜드를 샘플 라이선스로 재허가하지 않습니다. 회사·팀원 비공개 사진/원본, 가중치·환경·원 운영 원장·인증값은 게시하지 않습니다.

[Charts · 그래프 · Biểu đồ](CHARTS.md) · [Repository inventory](REPOSITORY-FILES.json) · [ZIP SHA-256](SHA256SUMS.txt)
