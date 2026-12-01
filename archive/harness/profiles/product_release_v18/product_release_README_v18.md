# M&C 통합 검사 · 기존 호스트 연결 후보 v18

이 패키지는 **이미 구성되어 실행 중인 Windows 호스트의 검사 화면을 여는 연결 진입점**입니다. 모델·Python 환경·가중치·사진 원장·비공개 설치 등록을 포함하지 않습니다. 새 PC 독립 설치, 네 서비스의 현재 준비 상태, 최종 릴리즈 또는 외부 HTTPS 운영 완료를 뜻하지 않습니다. 기존 v12 안정 제출물과 v17 준비 자산은 별도로 보존합니다.

Gói này mở giao diện kiểm tra trên **máy Windows đã được cấu hình và đang chạy dịch vụ**. Không kèm mô hình, Python, trọng số, kho ảnh hay đăng ký riêng. Không chứng nhận cài độc lập trên máy mới, bốn dịch vụ đang sẵn sàng, phát hành cuối cùng hoặc HTTPS công khai. Giữ riêng bản v12 và các tài sản v17.

## 제품과 실행 위치 / Sản phẩm và nơi chạy

| 선택 / Lựa chọn | 진입점과 실제 지원 범위 / Điểm vào và phạm vi |
|---|---|
| Thread | 등록된 기존 호스트의 `/`. 원 DINOv3-7B로 명시 확정한 의심 ROI의 지원 두 유형을 조건부 비교합니다. 자동 위치 검출이 아닙니다. / So sánh hai loại có điều kiện trên ROI nghi ngờ đã xác nhận; không tự phát hiện vị trí. |
| Surface named ROI | 등록된 기존 호스트의 `/`. 원 DINOv3-7B·GTweight200 head의 전체사진 분석을 이름 있는 부위에 연결합니다. / Ánh xạ phân tích toàn ảnh gốc vào các vùng có tên. |
| Team 사진 등록 · 부위 검사 | 등록된 기존 호스트의 `/photo-registration`. AMF/ANMF 선택 → 원본 PNG 등록·촬영 확인 → 기존 기준 선택 또는 명시적 새 기준/버전 저장 → 원 전체 영역 저장·확정 → 같은 사진의 부위별 화면으로 이동합니다. / Chọn AMF/ANMF → đăng ký PNG gốc → kiểm tra ảnh → chọn hoặc lưu tham chiếu rõ ràng → lưu và xác nhận toàn ảnh → duyệt vùng của cùng ảnh. |
| Team 원 전체사진 | 별도로 등록된 원 모델 서비스의 `/`. 원 DINOv2 ViT-S/14·제공된 AMF/ANMF head/cut을 사용하는 기존 전체사진 화면입니다. Team 부위 화면은 이 서비스의 원 분석을 연결합니다. / Giao diện toàn ảnh gốc với backbone/head/ngưỡng được cung cấp; màn hình vùng liên kết phân tích gốc này. |

정확한 포트는 `product_release_manifest_v18.json`과 비공개 설치 등록의 일치하는 항목을 사용합니다. 과거 포트·엔진 버전을 현재 준비 상태로 추정하지 않습니다. 서비스는 사용자 PC의 loopback에서 실행하며, 모델에 필요한 기존 로컬·연구실 환경과 보호된 상주 소유를 별도로 유지해야 합니다. 이 런처는 모델이나 서버를 시작·중지·재적재하지 않습니다. 연구실 경합·타인 영향 위험·소유/필수 보호 관측 불능은 기존 소유자의 안전 중단 절차를 따릅니다.

Cổng chính xác phải khớp manifest và đăng ký riêng. Không suy ra trạng thái hiện tại từ cổng hay phiên bản engine cũ. Dịch vụ chạy ở loopback trên máy người dùng; môi trường mô hình tại máy hoặc phòng thí nghiệm và quyền sở hữu có bảo vệ được duy trì riêng. Launcher không khởi động, dừng hay nạp lại mô hình/máy chủ. Rủi ro tài nguyên được xử lý bởi cơ chế bảo vệ của chủ sở hữu hiện có.

## 새 폴더에서 확인하고 열기 / Kiểm tra và mở từ thư mục mới

1. 압축을 새 폴더에 풉니다. 관리자가 현재 네 서비스의 실제 자격을 확인한 비공개 설치 등록을 별도로 전달해야 합니다. 모델 환경·자격증명·settings·설치 등록을 공개 ZIP에 넣지 않습니다.
2. 읽기 전용 사전 확인은 이 폴더에서 `product_release_launcher_v18.ps1 -Action Validate -InstallationRegistration <비공개 등록 경로>`로 실행합니다. 기존 package/source/실제 프로세스 소유·원 Job·listener 검증을 재사용하며 설정 파일을 만들거나 화면을 열지 않습니다. 이는 실제 마우스 사용 검증이나 독립 설치 성공을 대신하지 않습니다.
3. `Setup.cmd`에서 같은 검토 등록을 선택합니다. `Start.cmd`에서 제품을 선택하면 검증된 기존 화면만 엽니다. 자동 사진 등록·검사·기준 저장·모델 적재·서비스 재시작은 없습니다.
4. Team은 사진의 원 전체 영역을 먼저 저장·명시 확정한 뒤 부위 화면으로 이동합니다. 부위는 이름을 지정하고 두 개 이상 저장·명시 확정합니다. 검사 버튼은 사용자가 누릅니다. 새 기준/새 버전 저장은 현재 사진에만 저장하는 동작과 별개이며 현장 승인을 뜻하지 않습니다. 저장한 기준도 별도로 선택·검토·확정합니다.
5. 부위 화면에서 결과·근거와 KO/VI 보고서를 확인합니다. 관찰·원인 검토·조치·담당·비고를 수정하면 원 분석과 구분되는 새 의견 차수로 저장한 뒤 재열기·인쇄/PDF를 확인합니다. 영역 변경은 현재 결과를 무효화하며 과거 원 분석·영역·의견 차수는 보존합니다. 등록 화면으로 이동하는 새 탭 안내가 제공되는 버전에서는 현재 사진 탭을 닫기 전에 미저장 내용을 저장합니다.
6. `Stop.cmd`는 연결 진입점만 끝냅니다. 빌린 서비스·모델에 STOP/END/kill을 보내지 않습니다. 다시 Start로 같은 소유 화면을 열 수 있습니다. 이미 종료된 서비스는 관리자가 실제 소유/보호를 확인해 별도로 준비해야 합니다.

Giải nén thư mục mới → nhận đăng ký riêng đã kiểm tra bốn dịch vụ → Validate chỉ đọc → Setup → Start chọn sản phẩm. Không tự gửi ảnh, chạy kiểm tra, lưu tham chiếu hay nạp lại mô hình. Với Team, lưu và xác nhận toàn ảnh trước, sau đó lưu/xác nhận ít nhất hai vùng có tên. Lưu tham chiếu không phải phê duyệt tại nhà máy. Lưu ý kiến thành phiên bản riêng trước khi mở lại/in/PDF. Đổi ROI làm mất hiệu lực kết quả hiện tại nhưng giữ lịch sử. Stop chỉ đóng kết nối; không gửi lệnh dừng đến dịch vụ mượn.

## 모델·실측과 해석 범위 / Mô hình, phép đo và giới hạn

공개 코드·모델·정책·런타임·샘플 식별자는 manifest에 기록하며 정확한 원 소스·환경·소유·기능 영수증은 비공개 등록에서 검증합니다. `service-source/`가 포함된 경우 별도로 공개 검토한 선택 코드 사본이며 이 런처가 그 사본을 실행하지 않습니다. 원 모델·정밀도·정책을 바꾸거나 새 학습·CAL 탐색·양자화를 수행하지 않습니다.

- Surface 원 head의 기존 학습은 TRAIN 양성 사진 43장·원 GT 56개에서 특징 양성 2,795행·음성 30,464행을 사용한 200 optimizer update 기록입니다. 기존 노출 DEV32의 TP3/FN9/FP0/TN20, 위치 GT20 중 2·예측3 중 2(IoU0.5·1:1)는 보존 기록이며 새 독립 평가가 아닙니다.
- Thread의 원 GT ROI27 조건부 기록 26/27·macro F1 0.9610은 자동 위치 검출부터의 성능이나 임의 ROI 성능이 아닙니다.
- Team의 원 학습 표본 수는 제공 자료에서 확인되지 않아 수치를 만들지 않습니다. 전체사진 semantic 결과의 부위별 공간 연결은 부위별 독립 모델 호출·점수·양품·유형 확률이나 instance 박스 성능이 아닙니다.

Các phép đo là hồ sơ đã có, không phải đánh giá độc lập mới hay chứng nhận tại nhà máy. Thread chỉ đo có điều kiện trên ROI GT. Các vùng Surface/Team ánh xạ kết quả toàn ảnh, không tạo suy luận, điểm, kết luận hay xác suất độc lập cho từng vùng. Mục tiêu gốc vẫn được giữ: phát hiện 95%, báo sai ảnh tốt không quá 2%, recall/precision vị trí mỗi loại 90% tại IoU0.5 và ghép 1:1, macro F1 loại hỗ trợ 0.90. Gói này không tuyên bố đã đạt các mục tiêu đó.

## 샘플과 공개 범위 / Ảnh mẫu và phạm vi công khai

포함 가능한 샘플은 이미 공개·사용 권리를 검토한 원 RGB PNG `samples/Thread-demo.png`, `samples/Surface-demo.png` 두 장과 원 `samples/LICENSE-CC-BY-SA-4.0.txt`뿐입니다. 원 바이트와 저자·원 출처·허용 범위를 유지합니다. 이미 노출된 선택 예시이며 새 독립 정확도 평가 자료가 아닙니다. Team의 비공개 사진·특징 bank·가중치·회사 자료·환경·runtime·qa-output·자격증명은 포함하지 않습니다. 선택된 과거 화면이 있으면 현재 실행 증거와 구분합니다.

Chỉ dùng hai PNG RGB gốc đã duyệt và giấy phép CC-BY-SA-4.0 nguyên bản. Giữ byte, tác giả, nguồn và phạm vi sử dụng; đây là ví dụ đã tiếp xúc. Không kèm dữ liệu/ảnh Team riêng, trọng số, môi trường, runtime, qa-output hay thông tin xác thực.

## 차단·복구와 배포 경계 / Chặn, phục hồi và giới hạn triển khai

등록·소스·패키지 해시·실제 소유가 일치하지 않거나 서비스가 종료 중이면 Validate/Setup/Start가 거절됩니다. 원 파일을 보존하고 현재 소유 등록과 실제 영수증을 확인합니다. 자동 수정·재시도·재시작·타 프로세스 종료를 하지 않습니다. 사진 업로드 또는 기준 저장의 결과가 불확실하면 같은 POST를 반복하지 않고 화면의 상태 확인·기존 기준 조회를 사용합니다.

후보 ZIP 생성과 새 폴더 Validate 통과만으로 릴리즈 완료가 되지 않습니다. 실제 새 폴더 Setup/Start/Stop/재열기, 허용 샘플과 지원 흐름의 마우스·수치 편집·검사·KO/VI 보고서 저장/재열기/PDF를 확인한 원 영수증이 필요합니다. 고정 Cloudflare HTTPS의 외부 실제 검사·보고서·상시 운영은 별도 검증 단계이며 이 loopback 런처는 공개 호스트·터널·원격 관리 권한을 열지 않습니다.

Nếu pin/chủ sở hữu không khớp hoặc dịch vụ đang đóng, giữ file gốc và kiểm tra đăng ký hiện hành; không tự sửa/thử lại/khởi động lại hay dừng tiến trình khác. Kết quả POST chưa rõ thì kiểm tra trạng thái/lịch sử thay vì gửi lại. Tạo ZIP hoặc Validate không chứng nhận hoàn tất phát hành: cần kiểm tra thực tế Setup/Start/Stop, mở lại, ROI, kiểm tra, báo cáo KO/VI và PDF từ thư mục mới. HTTPS Cloudflare và vận hành liên tục cần chứng cứ riêng.
