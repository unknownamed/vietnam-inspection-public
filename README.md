# M&C inspection showcase · final009

## 바로 다운로드 · Download · Tải xuống

- **[제출용 ZIP · Submission ZIP · ZIP nộp (2.64 MB)](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/mnc-submission-final009.zip)**
- **[발표자료 ZIP · Presentation ZIP · ZIP trình bày (1.25 GB)](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/mnc-presentation-final009.zip)**

### 보고서 원본 · Original reports · Báo cáo gốc

**[한국어 PDF](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/MNC-demo-R1-ko.pdf)** · **[English PDF](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/MNC-demo-R1-en.pdf)** · **[Tiếng Việt PDF](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/MNC-demo-R1-vi.pdf)**

최종 시연 R1 원본 · Original final-demo R1 PDFs · PDF R1 gốc của DEMO cuối. 각 2페이지 / 2 pages each / mỗi tệp 2 trang. [설명 · Details · Chi tiết](REPORTS.md)

비공개 저장소 접근 권한이 있는 GitHub 계정으로 로그인하세요. / Sign in with an authorized GitHub account. / Đăng nhập tài khoản GitHub có quyền truy cập.

![M&C inspection demo](media/overview.gif)

**[한국어 안내](README.ko.md) · [English guide](README.en.md) · [Hướng dẫn tiếng Việt](README.vi.md)**

공개 사진 → ROI 편집·확정 → 시연 결과 → 편집 보고서·PDF. 대표 GIF는 영어 전체 녹화의 저해상도 5fps 미리보기이며 전체 시간을 유지합니다. 실제 모델 재추론·공장 성능 자격이 아닌 독립 DEMO009입니다.

Public photo → ROI editing/confirmation → example results → editable report/PDF. The overview GIF is a lower-resolution 5-fps preview of the full English recording and retains the whole timeline. Independent DEMO009; no new model inference or factory qualification is claimed.

Ảnh công khai → sửa/xác nhận ROI → kết quả ví dụ → báo cáo/PDF có thể sửa. GIF tổng quan xem trước toàn bản ghi tiếng Anh ở độ phân giải thấp 5 fps, giữ toàn thời gian. DEMO009 độc lập, không khẳng định suy luận mô hình mới hay chứng nhận nhà máy.

[KO MP4](media/ko/demo.mp4) · [VI MP4](media/vi/demo.mp4) · [EN MP4](media/en/demo.mp4) · [Release final009](https://github.com/unknownamed/mnc-inspection-showcase/releases/tag/final009)

| 자료 / Material / Tài liệu | 내용 / Contents / Nội dung |
|---|---|
| `submission/` | 제출 ZIP 원 299파일 / 299 original submission files / 299 tệp nộp gốc |
| `media/{ko,vi,en}/` | 각 언어 MP4·PDF·첫 PNG / MP4, PDF, first PNG per language / MP4, PDF, PNG đầu mỗi ngôn ngữ |
| `FILE-MANIFEST.json` | 제출299+미리보기9 출처/SHA / provenance/SHA of 299+9 / nguồn/SHA 299+9 |
| [FILES.ko.md](FILES.ko.md) · [FILES.en.md](FILES.en.md) · [FILES.vi.md](FILES.vi.md) | 두 ZIP 모든299+1334파일·PNG별 원시간 / all ZIP files and PNG timestamps / mọi tệp ZIP và thời gian PNG |
| [지표 KO](docs/METRICS.ko.md) · [Metrics EN](docs/METRICS.en.md) · [Chỉ số VI](docs/METRICS.vi.md) | 모델별 지표·GT·분모·한계 / model metrics, GT, denominators, limits / chỉ số, GT, mẫu số, giới hạn |

Release assets: **mnc-submission-final009.zip** (2,635,724 bytes), **mnc-presentation-final009.zip** (1,252,955,012 bytes). The complete presentation asset contains whole GIFs and all 1,319 numbered PNGs; repository media are convenient previews. Check the Release page for upload status.

로컬 파일 CheckOnly와 동일14자산 HTTP 실제 검수를 구분합니다. 에이전트의 file:// GUI 진입은 정책 차단됐습니다. 실제 모델 연결은 기존 호스트·별도 환경/가중치가 필요하며 새 PC 설치기는 아닙니다. 이전 공개 HTTPS 시연은 종료되었습니다. 세부 검증·출처·실행법은 언어별 안내를 확인하세요.

Local file CheckOnly is distinct from actual HTTP acceptance of the same 14 assets. Agent file:// GUI navigation was policy-blocked. Real models require the existing host plus separate environment/weights; this is not a new-PC backend installer. The previous public HTTPS demo is closed. See the language guides for verification, attribution and launch details.

Phân biệt CheckOnly tệp cục bộ và kiểm tra HTTP thực tế cùng 14 tài sản. Điều hướng GUI file:// của tác nhân bị chính sách chặn. Mô hình thực cần máy chủ hiện có cùng môi trường/trọng số riêng; đây không phải bộ cài backend PC mới. DEMO HTTPS công khai trước đã đóng. Xem hướng dẫn theo ngôn ngữ để biết kiểm chứng, nguồn và cách chạy.

## 성능 · Performance · Hiệu năng

![Preserved development measurements](docs/charts/performance.png)

![Recorded TRAIN loss](docs/charts/training-progress.png)

보존된 개발 평가입니다. 학습 곡선은 각 200단계 TRAIN 손실이며 DEV 성능 추이가 아닙니다. 서로 다른 범위·목표·미측정을 구분합니다.

Preserved development evaluations. Curves show 200 TRAIN-loss steps per independent run, not validation-performance trends. Scopes, targets and missing measurements remain separate.

Kết quả phát triển đã lưu. Mỗi đường gồm 200 bước loss TRAIN riêng, không phải xu hướng hiệu năng DEV. Phân biệt phạm vi, mục tiêu và chỉ số chưa đo.

[한국어 상세](docs/METRICS.ko.md) · [English details](docs/METRICS.en.md) · [Chi tiết tiếng Việt](docs/METRICS.vi.md)

[Charts · 그래프 · Biểu đồ](CHARTS.md) · [Repository inventory](REPOSITORY-FILES.json) · [ZIP SHA-256](SHA256SUMS.txt)
