# M&C 통합 검사 · 로컬 프론트 검증 후보 · README v26

이 v24는 **기존 호스트에 연결해 새 폴더에서 검증하는 로컬 실행 후보**입니다. 기존 v23의 ZIP·새 폴더 Setup/Start·브라우저 품목 선택 화면 검증은 보존합니다. 이번 후보에 연결한 보고서 경로의 KO/VI·저장 이력·PDF 검증은 진행 중이며, 안정 릴리즈·외부 HTTPS·전체 기능 완료를 뜻하지 않습니다. 필요한 기존 서비스·모델·환경과 실제 소유가 유지되어야 합니다. / v24 là **bản chạy thử tại máy, mở từ thư mục mới và nối tới máy chủ đã cấu hình**. Giữ chứng cứ ZIP/Setup/Start/trang chọn sản phẩm của v23. Đang kiểm chứng KO/VI, lịch sử và PDF của luồng báo cáo được nối; chưa chứng nhận bản ổn định, HTTPS hay toàn bộ chức năng. Phải duy trì dịch vụ, mô hình, môi trường và đúng chủ sở hữu hiện có.

이 패키지는 **이미 구성되어 실행 중인 Windows 호스트의 검사 화면을 여는 연결 진입점**입니다. 모델·Python 환경·가중치·사진 원장·비공개 설치 등록을 포함하지 않습니다. 새 PC 독립 설치, 네 서비스의 현재 준비 상태, 최종 릴리즈 또는 외부 HTTPS 운영 완료를 뜻하지 않습니다. 기존 v12 안정 제출물과 v17 준비 자산은 별도로 보존합니다.

Gói này mở giao diện kiểm tra trên **máy Windows đã được cấu hình và đang chạy dịch vụ**. Không kèm mô hình, Python, trọng số, kho ảnh hay đăng ký riêng. Không chứng nhận cài độc lập trên máy mới, bốn dịch vụ đang sẵn sàng, phát hành cuối cùng hoặc HTTPS công khai. Giữ riêng bản v12 và các tài sản v17.


## 후보 실행과 로컬 검증 / Chạy bản thử và kiểm chứng tại máy

이 ZIP은 **새 폴더에서 로컬 프론트를 실행해 실제 사용을 검증하는 후보**입니다. 기능 검증을 먼저 끝낸 안정판이라는 뜻이 아닙니다. Setup/Start는 정확한 기존 API 화면만 열며 새 서버·모델·외부 중계를 만들지 않습니다. 미실행·실패·차단된 로컬 사례는 manifest의 `remaining_local_cases`에 보존합니다. 직접 PDF 다운로드, 짧은 유형·원인·조치, ROI/오류/연속 검사 등 남은 기능은 이 로컬 프론트에서 테스트하고 수정합니다. 후보 제작을 위해 새 검사 결과나 유형 성능 평가를 먼저 요구하지 않습니다.

Đây là **bản thử để chạy giao diện tại máy từ thư mục mới và kiểm chứng sử dụng thực tế**, chưa phải bản ổn định đã đạt toàn bộ chức năng. Setup/Start chỉ mở API hiện có đã được xác định đúng chủ sở hữu; không tạo máy chủ, mô hình hay relay mới. Các ca chưa chạy/thất bại/bị chặn được giữ trong `remaining_local_cases`. Kiểm tra và sửa việc tải PDF trực tiếp, nội dung ngắn loại/nguyên nhân/hành động, ROI, lỗi và yêu cầu liên tiếp trên giao diện này. Không đòi kết quả kiểm tra mới hoặc đánh giá F1 trước khi tạo bản thử.

Các mục ngắn dành cho kiểm tra viên là **Loại lỗi / Nguyên nhân / Biện pháp** (유형 / 원인 / 조치). Nguyên nhân là khả năng dự đoán từ đặc điểm ảnh, loại hỗ trợ, thông tin sẵn có và cơ chế thông thường; không được viết như sự thật đã xác nhận hoặc thao tác đã thực hiện. Không yêu cầu độ chính xác100%, hồ sơ công đoạn hay hoàn tất kiểm tra vật lý làm điều kiện để hiển thị dự đoán hoặc tạo bản thử. Không tạo phần trăm chưa có cơ sở.

**PDF 내보내기 / Xuất PDF**는 선택한 저장 보고서 차수의 파일을 직접 다운로드한 뒤 KO/VI·사진·ROI·판정·검수 내용과 차수가 일치하는지 다시 열어 확인하는 기능입니다. 기존 지원 경로에서 직접 받은 KO/VI PDF의 저장 차수·사진·ROI와 전체 페이지를 확인했습니다. 이번 수정본은 호환되는 실제 검증을 재사용하며, 새 폴더 연결·남은 기능과 전체 안정 릴리즈 자격은 따로 확인합니다. `window.print()`나 인쇄창 호출만으로 직접 내보내기가 완료되지 않습니다. 운영체제/브라우저 인쇄창·물리 프린터는 로컬 완료의 필수 관문이 아닙니다. / Xuất PDF phải tải trực tiếp đúng phiên bản báo cáo đã lưu và mở lại để kiểm tra nội dung đầy đủ. Chỉ gọi cửa sổ in không hoàn tất chức năng này; thao tác máy in vật lý không phải điều kiện bắt buộc.

로컬30개 사례를 실제 확인해 통과한 안정 릴리즈를 보존한 뒤, 같은 릴리즈의 외부 HTTPS 연결·추론·보고서·상주 운영 H01–H03을 별도로 확인합니다. 외부 미실행은 로컬 후보 제작을 막거나 외부 PASS로 바꾸지 않습니다. / Sau khi kiểm chứng30 ca tại máy và giữ bản ổn định, kiểm chứng riêng H01–H03 qua HTTPS cố định. Chưa chạy bên ngoài không chặn tạo bản thử tại máy và cũng không có nghĩa đã đạt bên ngoài.

## 제품과 실행 위치 / Sản phẩm và nơi chạy

| 선택 / Lựa chọn | 진입점과 실제 지원 범위 / Điểm vào và phạm vi |
|---|---|
| Thread | 등록된 기존 호스트의 `/`. 원 DINOv3-7B로 명시 확정한 의심 ROI의 지원 두 유형을 조건부 비교합니다. 자동 위치 검출이 아닙니다. / So sánh hai loại có điều kiện trên ROI nghi ngờ đã xác nhận; không tự phát hiện vị trí. |
| Surface named ROI | 등록된 기존 호스트의 `/`. 원 DINOv3-7B·GTweight200 head의 전체사진 분석을 이름 있는 부위에 연결합니다. / Ánh xạ phân tích toàn ảnh gốc vào các vùng có tên. |
| Team 사진 등록 · 부위 검사 | 등록된 기존 호스트의 `/product-start`에서 AMF/ANMF를 선택하고 `/photo-registration`으로 이동. AMF/ANMF 선택 → 원본 PNG 등록·촬영 확인 → 기존 기준 선택 또는 명시적 새 기준/버전 저장 → 원 전체 영역 저장·확정 → 같은 사진의 부위별 화면으로 이동합니다. / Chọn AMF/ANMF → đăng ký PNG gốc → kiểm tra ảnh → chọn hoặc lưu tham chiếu rõ ràng → lưu và xác nhận toàn ảnh → duyệt vùng của cùng ảnh. |
| Team 원 전체사진 | 별도로 등록된 원 모델 서비스의 `/`. 원 DINOv2 ViT-S/14·제공된 AMF/ANMF head/cut을 사용하는 기존 전체사진 화면입니다. Team 부위 화면은 이 서비스의 원 분석을 연결합니다. / Giao diện toàn ảnh gốc với backbone/head/ngưỡng được cung cấp; màn hình vùng liên kết phân tích gốc này. |

정확한 포트는 `product_release_manifest_v24.json`과 비공개 설치 등록의 일치하는 항목을 사용합니다. 과거 포트·엔진 버전을 현재 준비 상태로 추정하지 않습니다. 서비스는 사용자 PC의 loopback에서 실행하며, 모델에 필요한 기존 로컬·연구실 환경과 보호된 상주 소유를 별도로 유지해야 합니다. 이 런처는 모델이나 서버를 시작·중지·재적재하지 않습니다. 연구실 경합·타인 영향 위험·소유/필수 보호 관측 불능은 기존 소유자의 안전 중단 절차를 따릅니다.

Cổng chính xác phải khớp manifest và đăng ký riêng. Không suy ra trạng thái hiện tại từ cổng hay phiên bản engine cũ. Dịch vụ chạy ở loopback trên máy người dùng; môi trường mô hình tại máy hoặc phòng thí nghiệm và quyền sở hữu có bảo vệ được duy trì riêng. Launcher không khởi động, dừng hay nạp lại mô hình/máy chủ. Rủi ro tài nguyên được xử lý bởi cơ chế bảo vệ của chủ sở hữu hiện có.

## 새 폴더에서 확인하고 열기 / Kiểm tra và mở từ thư mục mới

1. 압축을 새 폴더에 풉니다. 관리자가 네 기존 서비스의 정확한 소유·Job·소스·loopback을 확인한 후보 연결 등록을 별도로 전달해야 합니다. 모델 환경·자격증명·settings·설치 등록을 공개 ZIP에 넣지 않습니다.
2. 읽기 전용 사전 확인은 이 폴더에서 `product_release_launcher_v24.ps1 -Action Validate -InstallationRegistration <비공개 등록 경로>`로 실행합니다. 기존 package/source/실제 프로세스 소유·원 Job·listener 검증을 재사용하며 설정 파일을 만들거나 화면을 열지 않습니다. 이는 실제 마우스 사용 검증이나 독립 설치 성공을 대신하지 않습니다.
3. `Setup.cmd`에서 같은 검토 등록을 선택합니다. `Start.cmd`는 기본 제품 선택 화면(`home`)을 엽니다. 이 별칭은 기존 Team 부위 앱의 정확한 `127.0.0.1:8908/product-start` GET으로만 연결하며 다섯 번째 서비스가 아닙니다. 그 화면에서 지원 제품을 고릅니다. 자동 사진 등록·검사·기준 저장·모델 적재·서비스 재시작은 없습니다.
4. Team은 사진의 원 전체 영역을 먼저 저장·명시 확정한 뒤 부위 화면으로 이동합니다. 부위는 이름을 지정하고 두 개 이상 저장·명시 확정합니다. 검사 버튼은 사용자가 누릅니다. 새 기준/새 버전 저장은 현재 사진에만 저장하는 동작과 별개이며 현장 승인을 뜻하지 않습니다. 저장한 기준도 별도로 선택·검토·확정합니다.
5. 부위 화면에서 결과·근거와 KO/VI 보고서를 확인합니다. 관찰·원인 검토·조치·담당·비고를 수정하면 원 분석과 구분되는 새 의견 차수로 저장한 뒤 재열기·PDF 직접 다운로드와 전체 페이지를 확인합니다. 영역 변경은 현재 결과를 무효화하며 과거 원 분석·영역·의견 차수는 보존합니다. 등록 화면으로 이동하는 새 탭 안내가 제공되는 버전에서는 현재 사진 탭을 닫기 전에 미저장 내용을 저장합니다.
6. `Stop.cmd`는 연결 진입점만 끝냅니다. 빌린 서비스·모델에 STOP/END/kill을 보내지 않습니다. 다시 Start로 같은 소유 화면을 열 수 있습니다. 이미 종료된 서비스는 관리자가 실제 소유/보호를 확인해 별도로 준비해야 합니다.

Giải nén thư mục mới → nhận đăng ký riêng đã kiểm tra bốn dịch vụ → Validate chỉ đọc → Setup → Start mở màn hình chọn sản phẩm mặc định của ứng dụng hiện có (`home`, chỉ GET cố định trên cổng 8908). Không tạo dịch vụ thứ năm. Không tự gửi ảnh, chạy kiểm tra, lưu tham chiếu hay nạp lại mô hình. Với Team, lưu và xác nhận toàn ảnh trước, sau đó lưu/xác nhận ít nhất hai vùng có tên. Lưu tham chiếu không phải phê duyệt tại nhà máy. Lưu ý kiến thành phiên bản riêng trước khi mở lại/tải PDF. Đổi ROI làm mất hiệu lực kết quả hiện tại nhưng giữ lịch sử. Stop chỉ đóng kết nối; không gửi lệnh dừng đến dịch vụ mượn.

## Codex 문안 작성과 운영 범위 / Vai trò Codex và phạm vi vận hành

이 문서는 로컬 프론트 검증 후보 v24의 실행 안내입니다. 실행 파일·manifest 이름은 이 후보와 일치하며, 패키지 제작·새 폴더 실행·작업자 사용 검증의 실제 결과를 각각 확인해야 합니다. 안정 릴리즈·외부 운영 자격은 해당 검증 뒤 별도로 고정합니다.

Codex는 기존 비전 모델이 실제로 처리한 사진·명시 확정 ROI·원 분석과 작업자 관찰을 바탕으로 짧은 KO/VI 설명, 가능한 원인과 확인·조치를 작성하는 언어모델 역할입니다. 비전 모델을 대체하거나 사진에서 새 유형을 분류하지 않으며, 원 점수를 확률로 변환하거나 원 분석·ROI·정답을 고치지 않습니다. 지원 유형과 원 관찰은 원 프로필의 의미를 유지합니다. 원인이 확정됐거나 제안한 조치를 이미 수행했다고 쓰지 않습니다.

설정 기본은 **gpt-6.1-sol / medium**입니다. 단순 정보 추출·정리는 low, 근거 충돌을 검토해야 하는 제한된 작업은 사유를 남겨 high를 선택할 수 있으며 ultra를 자동 기본값이나 재시도로 사용하지 않습니다. 현재 검증 호출은 모두 medium이며, Claude나 별도 OpenAI API 키를 새로 설정하는 흐름이 아닙니다. 실제 사용 모델·추론 수준·생성 출처는 해당 요청의 관측 기록과 저장 문안 차수에 결속합니다. 설정 이름만으로 실제 호출 성공을 주장하지 않습니다. 기존 Windows 호스트의 승인된 Codex 인증이 필요하며, 방문자 화면이나 ZIP에 계정·토큰·인증 파일을 넣지 않습니다. 호스트 인증·서비스·모델이 준비되지 않은 PC에서 ZIP만으로 생성이나 검사가 실행되는 것은 아닙니다.

Thread는 명시 확정한 의심 ROI의 원 조건부 두 유형을 보존합니다. Surface는 원 전체사진 이진 판정과 실제 위치 관찰을 보존하며 지원하지 않는 세부 유형을 만들지 않습니다. Team은 처리된 원 컴포넌트의 지원 유형만 연결합니다. 지원 유형이 없는 ANMF 음성 사례나 원 위치가 없는 Surface 부위는 원 사실과 추가 육안 확인 안내를 작성하며, 유형·원인이나 부위별 독립 정상 판정을 채워 넣지 않습니다. 이러한 사실 어댑터의 소스·합성 검사는 원 모델 출력, 실제 생성, 화면·이력·PDF 연결의 실제 통과와 구분합니다.

한 사진의 유한 파일럿 성공은 새 사진·연속 검사·동시 요청·취소·알 수 없는 응답의 재연결·서비스 재시작·네 지원 프로필의 운영 완료를 대신하지 않습니다. 같은 바인딩의 생성 중복은 영구 요청 기록으로 막고, 상태 조회와 명시적 취소는 원 요청에 연결해야 합니다. 저장 결과가 불명확하면 문안을 보존하고 기존 요청을 조회하며 생성·저장을 자동 반복하지 않습니다. 현재 후보의 실제 통과·실패·미실행 범위는 원 영수증과 manifest의 남은 사례를 따릅니다. 외부 HTTPS와 상시 연속 운영은 별도 실제 검증 전 완료로 표시하지 않습니다.

Codex soạn giải thích KO/VI ngắn từ phân tích thị giác gốc, ROI đã xác nhận và quan sát của người kiểm tra. Không thay thế mô hình thị giác, phân loại lại ảnh, tạo xác suất hay sửa kết quả gốc. Mặc định cấu hình là **gpt-6.1-sol / medium**; mô hình và mức suy luận thực tế phải khớp nguồn gốc của văn bản đã lưu. Cần xác thực Codex đã được cho phép trên máy chủ Windows; không đặt tài khoản, token hoặc tệp xác thực trong ZIP hay giao diện khách.

Thread giữ hai loại có điều kiện gốc; Surface giữ kết luận toàn ảnh và vị trí thực; Team chỉ nối loại của thành phần gốc đã được xử lý. Khi không có loại đủ điều kiện, chỉ tóm tắt sự thật gốc và bước kiểm tra bằng mắt, không tự tạo loại/nguyên nhân/kết luận bình thường riêng từng vùng. Kiểm tra nguồn hay dữ liệu giả lập không chứng nhận gọi Codex thực tế hoặc tích hợp giao diện/lịch sử/PDF. Thành công một lần thử không chứng nhận ảnh mới, yêu cầu liên tiếp, đồng thời, hủy, phục hồi, khởi động lại hay đủ bốn hồ sơ. Tra cứu đúng yêu cầu đã có khi chưa biết kết quả; không tự gửi lại. HTTPS và vận hành liên tục vẫn cần chứng cứ thực tế riêng.

## 제품 문안의 실제 실행 기록 / Ghi nhận chạy nội dung thực tế

기존 호스트에서 관측 모델 gpt-6.1-sol / medium으로 실행하고 생성 문안 R1을 저장한 대표 두 건입니다. 같은 사진의 원 비전 분석을 재사용했으며 새 비전 추론·학습·보정은 수행하지 않았습니다.

| 품목·출력 범위 / Phạm vi | 생성 횟수 | 입력 토큰 | 출력 토큰 | 추론 토큰(출력에 포함) | 전용 작업 실행 시간 |
|---|---:|---:|---:|---:|---:|
| 표면 · 원 위치 없는 부위의 확인 안내 / Bề mặt, hướng dẫn kiểm tra vùng | 1 | 13,015 | 414 | 201 | 14.333초 |
| 알루미늄 중간 프레임 · 지원 유형 없는 두 부위 확인 안내 / Khung giữa, hai vùng không có loại lỗi | 1 | 13,026 | 281 | 77 | 11.239초 |

이는 두 건의 관측값이며 전체 개발 비용이나 다른 사진의 지연·정확도를 뜻하지 않습니다. 위 시간은 전용 작업 프로세스 구간입니다. 사전 검증·원 결과 조회·화면/파일 수신을 포함한 전체 대기시간은 더 길 수 있습니다. 유형 없는 출력에서 세부 유형이나 확정 원인을 만들어 넣지 않았으며, 저장 차수 읽기·PDF 내보내기로 문안을 다시 생성하지 않습니다. 현재 API의 별도 저장본 조회는 76.453초로 관측돼 조회 지연은 남은 개선 항목입니다.

Hai lần chạy dùng mô hình quan sát được gpt-6.1-sol / medium, lưu R1 và tái sử dụng phân tích thị giác gốc. Không huấn luyện, hiệu chỉnh hay suy luận thị giác mới. Thời gian trong bảng chỉ là khoảng chạy tiến trình riêng, không bao gồm toàn bộ kiểm tra đầu vào, đọc kết quả hoặc nhận tệp. Token suy luận nằm trong token đầu ra. Đọc lại và xuất PDF không tạo nội dung lần nữa. Không suy ra loại lỗi hoặc nguyên nhân đã xác nhận khi đầu ra gốc không hỗ trợ. Tra cứu bản lưu riêng đã ghi nhận 76,453 giây; độ trễ đọc vẫn cần cải thiện.

Mặc định dùng medium; tác vụ trích xuất đơn giản có thể dùng low, xem xét xung đột bằng chứng có lý do cụ thể có thể dùng high. Không dùng ultra mặc định hay tự thử lại, không thêm Claude hoặc khóa OpenAI API riêng. Người quản lý giữ xác thực Codex trên máy chủ hiện có; khách không nhận tệp xác thực trong ZIP. Chạy Setup/Start trên máy đã được cấu hình, xác nhận vùng và kiểm tra gốc trước khi bấm tạo nội dung. Khi trạng thái chưa rõ, tra cứu đúng yêu cầu; không gửi lại việc kiểm tra hoặc tạo nội dung.

## 모델·실측과 해석 범위 / Mô hình, phép đo và giới hạn

공개 코드·모델·정책·런타임·샘플 식별자는 manifest에 기록하며 정확한 원 소스·환경·소유·기능 영수증은 비공개 등록에서 검증합니다. `service-source/`가 포함된 경우 별도로 공개 검토한 선택 코드 사본이며 이 런처가 그 사본을 실행하지 않습니다. 원 모델·정밀도·정책을 바꾸거나 새 학습·CAL 탐색·양자화를 수행하지 않습니다.

- Surface 원 head의 기존 학습은 TRAIN 양성 사진 43장·원 GT 56개에서 특징 양성 2,795행·음성 30,464행을 사용한 200 optimizer update 기록입니다. 기존 노출 DEV32의 TP3/FN9/FP0/TN20, 위치 GT20 중 2·예측3 중 2(IoU0.5·1:1)는 보존 기록이며 새 독립 평가가 아닙니다.
- Thread의 원 GT ROI27 조건부 기록 26/27·macro F1 0.9610은 자동 위치 검출부터의 성능이나 임의 ROI 성능이 아닙니다.
- Team의 원 학습 표본 수는 제공 자료에서 확인되지 않아 수치를 만들지 않습니다. 전체사진 semantic 결과의 부위별 공간 연결은 부위별 독립 모델 호출·점수·양품·유형 확률이나 instance 박스 성능이 아닙니다.

Các phép đo là hồ sơ đã có, không phải đánh giá độc lập mới hay chứng nhận tại nhà máy. Thread chỉ đo có điều kiện trên ROI GT. Các vùng Surface/Team ánh xạ kết quả toàn ảnh, không tạo suy luận, điểm, kết luận hay xác suất độc lập cho từng vùng. Mục tiêu gốc vẫn được giữ: phát hiện 95%, báo sai ảnh tốt không quá 2%, recall/precision vị trí mỗi loại 90% tại IoU0.5 và ghép 1:1, macro F1 loại hỗ trợ 0.90. Gói này không tuyên bố đã đạt các mục tiêu đó.


## Team 컴포넌트 유형과 작업자 관찰 / Loại thành phần và quan sát của người vận hành

Team의 등록된 컴포넌트 유형 연결은 원 전체사진 분석에서 실제 선택·처리한 연결 영역의 원 특징과 형상으로 유형을 예측합니다. 표시 이름은 긁힘·마모 계열, 찍힘·돌출 형상 계열, 변색·잉크 등 색차 계열입니다. 이름 있는 작업자 부위는 같은 원사진의 실제 양성 픽셀과 처리된 컴포넌트를 공간으로 연결합니다. 부위마다 모델을 다시 실행하거나 원사진의 유형을 모든 부위에 복사하지 않습니다. 처리하지 않은 영역·범위 밖·내부 미분류는 양품으로 바꾸지 않습니다. 실제 예측이 있는 유형만 표시하며 모델 예측은 물리적 원인 확인이 아닙니다.

Liên kết loại của Team dùng đặc trưng và hình dạng gốc của thành phần thực sự được chọn và xử lý trong phân tích toàn ảnh: nhóm xước/mài mòn, nhóm lõm/lồi hình học, nhóm khác màu gồm đổi màu/mực. Vùng do người vận hành đặt tên liên kết với pixel dương và thành phần đã xử lý của cùng ảnh. Không chạy mô hình riêng cho từng vùng hoặc sao chép loại toàn ảnh cho mọi vùng. Phần chưa xử lý, ngoài phạm vi và chưa phân loại không được coi là đạt. Chỉ hiển thị dự đoán thực có; dự đoán loại không xác nhận nguyên nhân vật lý.

보고서의 작업자 관찰·원인 검토·조치·담당·비고는 원 분석과 별도로 작성·저장합니다. 추가 관찰 근거는 같은 사진·부위·보고서 차수에 결속합니다. 접촉·마찰에 관한 문헌 후보는 실제 처리된 긁힘·마모 영역, 같은 영역에 별도로 작성한 사진 관찰, 검토된 문헌의 적용 조건이 함께 맞을 때만 연결합니다. 접촉 물체·재질·공정·확정 원인을 사진이나 유형명에서 추정하지 않습니다. 원문 제목·판본·정확 위치·짧은 발췌와 조건을 확인합니다. 기능 검증용 관찰 기록은 현장 작업 또는 물리 확인의 증명이 아닙니다. 이 조건은 기존 R02 문헌 첨부에만 적용하며 일반적인 정성 원인 예측의 선행 조건은 아닙니다.

Quan sát, xem xét nguyên nhân, hành động, người phụ trách và ghi chú được tác giả lưu riêng với phân tích gốc. Bằng chứng quan sát gắn với cùng ảnh, vùng và phiên bản báo cáo. Ứng viên từ tài liệu về tiếp xúc/ma sát chỉ được liên kết khi vùng xước/mài mòn thực đã xử lý, quan sát ảnh được viết riêng cho chính vùng đó và điều kiện tài liệu đã duyệt cùng phù hợp. Không suy ra vật tiếp xúc, vật liệu, công đoạn hoặc nguyên nhân đã xác nhận từ ảnh hay tên loại. Kiểm tra tên tài liệu, phiên bản, vị trí chính xác, trích đoạn ngắn và điều kiện. Bản ghi kiểm chứng chức năng không chứng minh thao tác hiện trường hoặc kiểm tra vật lý. Điều kiện này chỉ áp dụng cho đính kèm tài liệu R02 hiện có, không phải điều kiện tiên quyết của dự đoán nguyên nhân định tính nói chung.

현재 화면의 기본 요약은 최신 저장 차수와, 저장 보고서는 사용자가 선택한 정확한 차수와 일치해야 합니다. 저장 결과를 알 수 없으면 입력을 보존하고 명시적 조회로 확인하며 저장을 자동 재전송하지 않습니다. 유형의 원 점수는 사용자 확률이 아니며 이 기능 연결·수치 동작 확인은 유형 F1, 검출·위치 성능, 원인 확률, 공장 자격을 입증하지 않습니다. 같은 원 분석을 다시 여는 흐름을 새 검사 버튼의 실제 실행 증거로 취급하지 않습니다.

Tóm tắt cơ bản phải khớp phiên bản lưu mới nhất; báo cáo đã lưu phải khớp đúng phiên bản được chọn. Nếu chưa biết kết quả lưu, giữ nội dung và đọc lại rõ ràng; không tự gửi lại thao tác lưu. Điểm nội bộ không phải xác suất cho người dùng. Việc kết nối chức năng/đối chiếu số không chứng minh F1 loại, hiệu năng phát hiện/vị trí, xác suất nguyên nhân hay chứng nhận nhà máy. Mở lại phân tích gốc không được coi là bằng chứng đã chạy nút kiểm tra mới.

## 샘플과 공개 범위 / Ảnh mẫu và phạm vi công khai

포함 가능한 샘플은 이미 공개·사용 권리를 검토한 원 RGB PNG `samples/Thread-demo.png`, `samples/Surface-demo.png` 두 장과 원 `samples/LICENSE-CC-BY-SA-4.0.txt`뿐입니다. 원 바이트와 저자·원 출처·허용 범위를 유지합니다. 이미 노출된 선택 예시이며 새 독립 정확도 평가 자료가 아닙니다. Team/3CAD 사진·데이터·공식 분할·수치 분류기 자산·특징 bank·가중치·회사 자료·환경·runtime·qa-output·자격증명은 포함하지 않습니다. 실행에 필요한 비공개 메타데이터는 기존 호스트 관리자가 원래 위치에서 따로 유지하며 공개 ZIP에 넣지 않습니다. 선택된 과거 화면이 있으면 현재 실행 증거와 구분합니다.

Chỉ dùng hai PNG RGB gốc đã duyệt và giấy phép CC-BY-SA-4.0 nguyên bản. Giữ byte, tác giả, nguồn và phạm vi sử dụng; đây là ví dụ đã tiếp xúc. Không kèm dữ liệu/ảnh Team riêng, trọng số, môi trường, runtime, qa-output hay thông tin xác thực.

## 차단·복구와 배포 경계 / Chặn, phục hồi và giới hạn triển khai

등록·소스·패키지 해시·실제 소유가 일치하지 않거나 서비스가 종료 중이면 Validate/Setup/Start가 거절됩니다. 원 파일을 보존하고 현재 소유 등록과 실제 영수증을 확인합니다. 자동 수정·재시도·재시작·타 프로세스 종료를 하지 않습니다. 사진 업로드 또는 기준 저장의 결과가 불확실하면 같은 POST를 반복하지 않고 화면의 상태 확인·기존 기준 조회를 사용합니다.

후보 ZIP 생성과 새 폴더 Validate 통과만으로 릴리즈 완료가 되지 않습니다. 실제 새 폴더 Setup/Start/Stop/재열기, 허용 샘플과 지원 흐름의 마우스·수치 편집·검사·KO/VI 보고서 저장/재열기/PDF를 확인한 원 영수증이 필요합니다. 고정 Cloudflare HTTPS의 외부 실제 검사·보고서·상시 운영은 별도 검증 단계이며 이 loopback 런처는 공개 호스트·터널·원격 관리 권한을 열지 않습니다.

Nếu pin/chủ sở hữu không khớp hoặc dịch vụ đang đóng, giữ file gốc và kiểm tra đăng ký hiện hành; không tự sửa/thử lại/khởi động lại hay dừng tiến trình khác. Kết quả POST chưa rõ thì kiểm tra trạng thái/lịch sử thay vì gửi lại. Tạo ZIP hoặc Validate không chứng nhận hoàn tất phát hành: cần kiểm tra thực tế Setup/Start/Stop, mở lại, ROI, kiểm tra, báo cáo KO/VI và PDF từ thư mục mới. HTTPS Cloudflare và vận hành liên tục cần chứng cứ riêng.


추가 양자화나 모델 변경은 이 후보에 포함하지 않습니다. 기존 원정밀도·상주 모델과 보호가 유지되는 현재 설정 PC가 필요합니다. 공개 샘플은 Thread·Surface 두 장뿐이며 Team/회사 사진·가중치·숫자 분류기·사적 설정은 포함하지 않습니다.

Không bổ sung lượng tử hóa hoặc thay đổi mô hình trong bản thử này. Cần máy hiện đã cấu hình, mô hình chính xác gốc đang được bảo vệ. Chỉ kèm hai ảnh công khai Thread/Surface; không kèm ảnh Team/công ty, trọng số, tài sản bộ phân loại số hay cấu hình riêng.
