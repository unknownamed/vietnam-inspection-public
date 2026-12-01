# M&C · 부품 품질검사 / Kiểm tra chất lượng linh kiện

**제출용 릴리즈 전용 저장소 · Kho dành riêng cho bản phát hành để nộp**

사진과 검사 부위를 확인하고, 실제 검사 결과를 한국어·베트남어 보고서와 PDF로 남기는 로컬 서비스입니다.

Dịch vụ cục bộ để xác nhận ảnh và vùng kiểm tra, rồi lưu kết quả kiểm tra thực tế thành báo cáo và PDF bằng tiếng Hàn hoặc tiếng Việt.

**배포·시연 페이지: [mnc-inspection-demo.pages.dev](https://mnc-inspection-demo.pages.dev/)**

**Trang triển khai và trình diễn: [mnc-inspection-demo.pages.dev](https://mnc-inspection-demo.pages.dev/)**

## 핵심은 하나의 검사 흐름을 연결하는 하네스 / Harness kết nối một quy trình kiểm tra

**하네스가 프론트의 조작을 받아 모델 실행과 결과·보고서·이력을 같은 검사 건으로 연결합니다.** 모델은 검사 추론을, 프론트는 입력과 결과 표시를 담당합니다. 제품 하네스는 하나입니다. 제출 ZIP에서 미사용 소스 사본을 제거했고, 하네스 모듈은 `mnc_harness/`를 기준으로 설명합니다.

**Harness nhận thao tác từ giao diện, kết nối mô hình, kết quả, báo cáo và lịch sử trong cùng một lượt kiểm tra.** Mô hình thực hiện suy luận; giao diện nhận đầu vào và hiển thị kết quả. Sản phẩm có một harness. Đã bỏ bản sao nguồn không dùng khỏi ZIP; các mô-đun harness được giải thích theo `mnc_harness/`.

```mermaid
flowchart TB
    F["프론트 / Giao diện · 사진·ROI·버튼 / Ảnh·ROI·nút"]
    subgraph H["하네스 하나 / Một harness"]
        A["입력·확정·버전 확인 / Xác minh đầu vào·xác nhận·phiên bản"]
        B["요청·실행 제어 / Điều phối yêu cầu·thực thi"]
        C["원 결과·부위 연결 / Liên kết kết quả gốc·vùng"]
        D["보고서 검증·차수 저장 / Xác minh báo cáo·lưu phiên bản"]
        E["결과·이력·PDF / Kết quả·lịch sử·PDF"]
        A --> B
        B -->|검증 결과 재사용 / Dùng lại kết quả hợp lệ| C
        C --> D
        D --> E
    end
    M["검사 모델 / Mô hình kiểm tra · 7B / AMF·ANMF"]
    L["문안 모델 / Mô hình nội dung · Codex"]
    F -->|사용자 요청 / Yêu cầu người dùng| A
    B -->|필요한 새 검사 / Kiểm tra mới khi cần| M
    M -->|원 분석 / Phân tích gốc| C
    C -->|명시적 문안 요청·근거 / Yêu cầu nội dung và căn cứ| L
    L -->|생성 후보 / Nội dung ứng viên| D
    E -->|저장 결과 / Kết quả đã lưu| F
```

### 버튼 → 하네스 → 결과 / Nút → harness → kết quả

| 버튼 / Nút | 하네스가 연결하는 일 / Harness xử lý | 모델 호출 / Gọi mô hình |
|---|---|---|
| 사진·ROI 등록/확정 / Đăng ảnh, ROI và xác nhận | 사진·품목·기준·부위 차수 확인과 저장 / Xác minh và lưu ảnh, sản phẩm, chuẩn, phiên bản vùng | 없음 / Không |
| 검사 / Kiểm tra | 확정·소유·자원·중복 확인 → 실행 또는 유효한 원 결과 재사용 → 부위 연결 / Xác minh xác nhận, sở hữu, tài nguyên, chống trùng → thực thi hoặc dùng lại kết quả hợp lệ → liên kết vùng | 새 검사 필요 시 검사 모델 / Mô hình kiểm tra khi cần mới |
| 원인·조치 문안 / Nội dung nguyên nhân/biện pháp | 원 분석+근거 → 생성 요청 → 사실·형식·차수 검증 → 저장 / Phân tích gốc+căn cứ → tạo → xác minh dữ kiện, định dạng, phiên bản → lưu | Codex. 검사 재호출 없음 / Codex, không kiểm tra lại |
| 보고서 편집·저장 / Sửa và lưu báo cáo | 작성자·현재 차수 확인 → 새 차수·이력 / Xác minh người viết, phiên bản → lưu phiên bản mới và lịch sử | 없음 / Không |
| 언어·이력·PDF / Ngôn ngữ, lịch sử, PDF | 선택한 저장 차수·언어 읽기 → 표시 또는 직접 PDF / Đọc đúng phiên bản/ngôn ngữ đã lưu → hiển thị hoặc PDF trực tiếp | 없음 / Không |
| 상태·취소 / Trạng thái, hủy | 원 요청 추적·정확한 취소·종료 확인 / Theo dõi yêu cầu gốc, hủy đúng yêu cầu, xác nhận kết thúc | 새 호출 없음 / Không gọi mới |

입력 오류, ROI 변경, 생성 검증 실패와 취소는 하네스가 원 요청·원 결과·현재 차수와 함께 관리합니다. 대기 초과만으로 같은 검사를 재제출하지 않습니다. 원 모델 판정과 문안 생성은 역할을 구분하며 자세한 실행 확인 범위는 아래 설치 안내를 따릅니다.

Harness quản lý lỗi đầu vào, thay đổi ROI, lỗi xác minh nội dung và hủy cùng yêu cầu gốc, kết quả gốc, phiên bản hiện tại. Hết thời gian chờ không tự gửi lại kiểm tra. Phán định mô hình và tạo nội dung có vai trò riêng; phạm vi thực thi đã xác nhận nằm trong hướng dẫn cài đặt bên dưới.

**[한국어: 연결 구조·책임·버튼별 흐름·검사 순서](docs/guide/architecture.ko.md#control-flow)** · **[Tiếng Việt: kết nối, trách nhiệm, luồng từng nút và trình tự kiểm tra](docs/guide/architecture.vi.md#control-flow)**

[실제 하네스 파일·역할](docs/guide/architecture.ko.md#harness-internals) · [Tệp và vai trò thực tế](docs/guide/architecture.vi.md#harness-internals) · 설치 ZIP 배치는 상세 문서 부록 / Bố trí ZIP ở phụ lục tài liệu chi tiết.

**[로컬 제출 릴리즈 다운로드](https://github.com/unknownamed/mnc-inspection-release/releases/tag/mnc-local-submission-v1)** · 실행 ZIP 한 개, 한국어·베트남어 안내, 원본 영상·GIF를 제공합니다. 설치 런처와 학습 자산을 포함하며 큰 기본 모델은 고정 모델명·버전으로 준비합니다.

**[Tải bản phát hành cục bộ để nộp](https://github.com/unknownamed/mnc-inspection-release/releases/tag/mnc-local-submission-v1)** · Một ZIP chạy, hướng dẫn Hàn–Việt và video/GIF gốc. Kèm trình cài/chạy và tài sản đã huấn luyện; chuẩn bị mô hình nền lớn theo tên/phiên bản cố định.

새 폴더 설치는 완료했습니다. 새 모델 기동은 서버 자원 보호 조건으로 중단됐으며, 사용자 요청에 따라 추가 테스트 없이 게시합니다. 최초 서버·모델·로그인 설정이 필요합니다. **[설치 범위와 알려진 제한](docs/guide/installation-status.md)**.

Đã cài vào thư mục mới. Khởi động mô hình mới bị dừng theo bảo vệ tài nguyên máy chủ; công bố không kiểm thử thêm theo yêu cầu người dùng. Cần thiết lập máy chủ, mô hình và đăng nhập lần đầu. **[Phạm vi và giới hạn đã biết](docs/guide/installation-status.md)**.

| 한국어 | Tiếng Việt |
|---|---|
| [소개·설치·사용법](docs/guide/overview.ko.md) | [Giới thiệu, cài đặt và sử dụng](docs/guide/overview.vi.md) |
| [학습·평가·실측 성능](docs/guide/performance.ko.md) | [Huấn luyện, đánh giá và kết quả đo](docs/guide/performance.vi.md) |
| [버튼 동작·하네스·에이전트·스킬 구조](docs/guide/architecture.ko.md) | [Nút, harness, tác nhân và skill](docs/guide/architecture.vi.md) |

## 실제 로컬 프론트 / Giao diện cục bộ thực tế

**[원본 실행 화면 영상 · Video giao diện hoạt động gốc](https://drive.google.com/file/d/1x1op-cG_Yp3yufwdmRT-WbPMwdksG7-2/view)**

![실제 프론트 연속 화면 / Ghi liên tục giao diện thực tế](docs/media/local-surface-flow.gif)

덧붙인 제목·설명 자막 없이 실제 브라우저 화면을 연속 녹화했습니다. 두 ROI 선택, 언어 전환과 저장 결과 확인 장면입니다. 이 녹화에서는 이미 완료한 검사 결과를 읽으며 새 추론을 반복하지 않습니다. [화면 자료의 범위](docs/guide/media-provenance.md).

Ghi liên tục màn hình trình duyệt thực tế, không thêm tiêu đề hoặc phụ đề. Hiển thị chọn hai ROI, đổi ngôn ngữ và xem kết quả đã lưu. Bản ghi này đọc kết quả kiểm tra đã hoàn tất, không chạy suy luận lại. [Phạm vi tư liệu](docs/guide/media-provenance.md).

## 사용 흐름 / Quy trình sử dụng

![사용 흐름 / Quy trình sử dụng](docs/media/local-use-flow.svg)

## 학습·실측 / Huấn luyện và kết quả đo

사전학습 DINOv3-7B를 고정하고 별도 head를 학습했습니다. 아래 수치는 노출된 개발 평가 자료의 실측이며 독립 최종시험·공장 성능이 아닙니다.

Giữ cố định DINOv3-7B đã tiền huấn luyện và huấn luyện head riêng. Các số dưới đây được đo trên dữ liệu phát triển đã sử dụng; chưa phải kiểm thử cuối cùng độc lập hoặc hiệu năng tại nhà máy.

| 구성·범위 / Cấu hình và phạm vi | 불량 검출 / Phát hiện lỗi | 정상 오탐 / Báo lỗi nhầm ảnh tốt |
|---|---:|---:|
| 우리 / Nhóm chúng tôi · 7B Casting · DEV160 | 80/80 · 100% | 0/80 · 0% |
| 우리 / Nhóm chúng tôi · 7B Surface · DEV32 | 3/12 · 25% | 0/20 · 0% |
| 팀원 / Thành viên nhóm · AMF 학습 head / head đã huấn luyện | 306/477 · 64.15% | 20/579 · 3.45% |
| 팀원 / Thành viên nhóm · ANMF 학습 head / head đã huấn luyện | 138/447 · 30.87% | 3/536 · 0.56% |

Thread 유형은 **정답 ROI 제공 조건에서** 26/27, macro F1 **0.961039**입니다. 자동 검출부터의 성능은 아닙니다. 표의 구성은 평가 자료·범위가 다르므로 동일 조건의 순위로 해석하지 않습니다. 세부 방법·분모·위치 지표·한계는 언어별 성능 안내에 정리했습니다.

Phân loại Thread đạt 26/27, macro F1 **0.961039 khi đã cung cấp ROI chuẩn**; không phải hiệu năng từ bước tự phát hiện. Dữ liệu và phạm vi của các cấu hình trong bảng khác nhau, không dùng để xếp hạng cùng điều kiện. Phương pháp, số mẫu, chỉ số định vị và giới hạn được trình bày trong hướng dẫn hiệu năng từng ngôn ngữ.

**배포·시연 페이지: [mnc-inspection-demo.pages.dev](https://mnc-inspection-demo.pages.dev/)**

**Trang triển khai và trình diễn: [mnc-inspection-demo.pages.dev](https://mnc-inspection-demo.pages.dev/)**
