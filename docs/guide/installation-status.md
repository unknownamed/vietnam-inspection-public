# 전체 설치 패키지 진행 상태 / Tiến độ gói cài đặt đầy đủ

[첫 화면 / Trang chính](../../README.md)

이 저장소에는 아직 완성 ZIP을 게시하지 않았습니다. 전체 설치 패키지의 새 기동 검증은 진행 중입니다. 개발 저장소의 기존 연결형 ZIP과 원 기록은 그대로 보존하며 이곳으로 가져오지 않습니다.

Kho này chưa đăng ZIP hoàn chỉnh. Đang kiểm chứng khởi động gói cài đầy đủ mới. Giữ nguyên ZIP kết nối cũ và hồ sơ ở kho phát triển; không chuyển chúng vào đây.

| 항목 / Hạng mục | 확인한 범위 / Phạm vi đã xác nhận |
|---|---|
| 기본 모델 / Mô hình nền | DINOv3-7B 고정 이름·버전과 파일별 SHA로 다운로드·캐시 재사용 준비. 큰 본체는 ZIP 제외. / Chuẩn bị tải hoặc dùng lại bộ nhớ đệm theo tên, phiên bản và SHA từng tệp; không đưa mô hình nền lớn vào ZIP. |
| 학습 가중치 / Trọng số đã huấn luyện | Surface·Thread head와 팀원 전용 backbone·AMF/ANMF head·판정/유형 자산을 로컬 배포 준비본에 수집. 새 완성 자산으로 게시하지 않음. / Đã tập hợp trong gói chuẩn bị cục bộ; chưa công bố là gói hoàn chỉnh mới. |
| 환경 / Môi trường | 별도 Windows 호스트·팀원 환경 설치와 메타데이터 검사 확인. 새 7B 실행 경로는 코드/메타데이터 검사 단계. / Đã kiểm tra cài môi trường Windows riêng và môi trường mô hình của thành viên; đường chạy 7B mới đang ở bước kiểm tra mã/siêu dữ liệu. |
| 실제 로컬 검사 / Kiểm tra cục bộ thực tế | 공개 Surface 사진의 두 ROI 확정, 기존 상주 모델 9회 특징 추출과 결과 저장 확인. 새 모델 기동 검증과 구분. / Đã xác nhận hai ROI, 9 lượt trích đặc trưng bằng mô hình thường trú và lưu kết quả; khác với kiểm chứng khởi động mô hình mới. |
| 새 기동 / Khởi động mới | 앞선 관측에서는 새 기동 미실행. 최신 사용자 허용에 따라 타인 작업을 유지하면서 현재 여유·합산 부하·정리 보호를 확인한 짧은 시험을 준비. / Chưa khởi động trong lần quan sát trước; theo cho phép mới, chuẩn bị thử ngắn sau khi kiểm tra tài nguyên còn lại, tải tổng và bảo vệ dọn dẹp, giữ nguyên tác vụ của người khác. |
| 외부 HTTPS / HTTPS bên ngoài | 배포하지 않음. 나중에 링크 추가. / Chưa triển khai; sẽ bổ sung liên kết sau. |

새 Surface 검사 뒤 문안 생성은 실행 기록의 세션 식별 검사에서 실패했고, 생성 결과를 저장본으로 승격하지 않았습니다. UTC 날짜만 찾는 코드가 로컬 날짜의 기록 폴더를 놓치는 경계를 확인해 별도 수정본과 로컬 검사를 준비했습니다. 현재 서비스에 새 수정본을 연결한 실제 생성 검증은 남아 있습니다. 원 검사·ROI와 이전 저장 보고서는 보존하며 같은 요청을 반복하지 않았습니다.

Sau lần kiểm tra Surface mới, bước tạo nội dung thất bại ở kiểm tra định danh phiên thực thi; kết quả tạo không được lưu thành báo cáo chính thức. Đã xác nhận lỗi ranh giới ngày: mã chỉ tìm ngày UTC nên bỏ sót thư mục ghi theo ngày cục bộ. Đã chuẩn bị bản sửa riêng và kiểm tra cục bộ; còn phải kết nối bản sửa với dịch vụ và kiểm chứng tạo nội dung thực tế. Giữ nguyên kết quả kiểm tra, ROI và báo cáo đã lưu; không gửi lại cùng yêu cầu.

완성본 확정에는 새 환경의 실제 기동·검사·소유 종료 정리, 취소·결과 저장 연결, 종료/재실행 후 과거 보고서 읽기와 수정된 문안 생성의 실제 확인이 필요합니다. 준비 코드·설치 성공·기존 서비스 재사용만으로 이 항목을 통과 처리하지 않습니다. 다른 사람의 작업이나 기존 정상 모델을 종료해 시험 자원을 확보하지 않습니다.

Để xác nhận gói hoàn chỉnh, còn cần kiểm chứng khởi động và kiểm tra thực tế trong môi trường mới, dọn đúng tiến trình sở hữu, kết nối hủy/lưu kết quả, đọc báo cáo cũ sau khi khởi động lại và tạo nội dung bằng bản sửa. Mã đã chuẩn bị, cài môi trường thành công hoặc dùng lại dịch vụ cũ không thay thế các kiểm chứng này. Không dừng công việc của người khác hay mô hình đang hoạt động để lấy tài nguyên thử nghiệm.
