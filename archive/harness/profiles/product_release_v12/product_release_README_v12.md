# M&C 산업사진 검사 시연 / Demo kiểm tra ảnh công nghiệp

하나의 다운로드에서 **Thread**, **Surface**, **Team AMF·ANMF**를 선택해 실행합니다. 사진 등록 → ROI 검토·저장·명시 확정 → 사용자 검사 → 결과·근거 → KO/VI 보고서 편집·저장·재열기·인쇄 흐름을 제공합니다. 자동 검사는 실행하지 않습니다.

Một bản tải xuống, ba lựa chọn: **Thread**, **Surface**, **Team AMF·ANMF**. Đăng ký ảnh → duyệt, lưu và xác nhận ROI → kiểm tra thủ công → kết quả → sửa, lưu, mở lại và in báo cáo KO/VI. Không tự chạy kiểm tra.

## 설치와 실행 / Cài đặt và chạy

**검증된 이 Windows PC의 기존 원정밀도 설치와 관리자가 제공한 비공개 설치 등록이 필요합니다.** 7B 외부 실행 연결과 Team의 별도 기존 모델 환경·원 가중치는 관리자가 준비합니다. 이 ZIP은 Python·환경·가중치·원 데이터셋·인증정보를 설치하거나 동봉하지 않습니다. 새 PC의 독립 설치·이동식 실행을 완료한 패키지는 아닙니다.

1. ZIP을 새 폴더에 풉니다. `Setup.cmd`를 클릭해 관리자가 제공한 **통합 설치 등록 JSON**을 선택합니다. JSON을 Setup 위로 드래그할 수도 있습니다. 사용자가 Python이나 개발 도구를 실행할 필요는 없습니다.
2. `Start.cmd`에서 **1 Thread / 2 Surface / 3 Team AMF·ANMF**를 선택합니다. 해당 소유 실행기의 준비 확인 뒤 브라우저가 열립니다. Team 화면 안에서 AMF 또는 ANMF를 명시 선택합니다.
3. 사진과 검사 영역을 확인하고 **저장 → 명시적 확정 → 검사**를 누릅니다. 원본 픽셀 X/Y/폭/높이를 마우스·터치·숫자로 편집할 수 있습니다. 원 모델이 지원하는 범위를 지킵니다.
4. 자동 측정과 작업자 의견을 구분해 보고서를 저장하고 수정 차수를 다시 엽니다. 미리보기·인쇄/PDF는 브라우저에서 수행합니다.
5. 마치면 `Stop.cmd`에서 **종료할 제품**을 선택하고 정리 완료를 기다립니다. 다시 Start하면 제품별 같은 저장소와 이전 이력을 엽니다. 다른 제품 서비스를 임의로 종료하지 않습니다. 종료 요청만으로 원격 정리 성공을 뜻하지 않습니다.

Cần môi trường gốc trên **PC Windows đã xác minh** và tệp đăng ký cài đặt riêng do quản trị viên cung cấp. Kết nối 7B và môi trường/mô hình Team được chuẩn bị riêng; ZIP không cài Python, môi trường hay trọng số. Giải nén → Setup (chọn hoặc kéo JSON đã duyệt) → Start, chọn sản phẩm → xác nhận ROI và kiểm tra. Stop chỉ dừng sản phẩm đã chọn và chờ thu dọn; Start lại giữ đúng kho ảnh/lịch sử. Chưa xác nhận cài đặt độc lập trên PC mới.

Setup의 제품별 저장소 UUID와 원 소스·모델·전처리·정책은 설치 등록에 고정합니다. Start마다 새 실행 ID만 만들고, 기존 기능 검증 예산을 초기화하거나 검사 권한을 늘리지 않습니다. 새 설치용 저장소와 과거 파일럿은 분리합니다. 저장소를 바꾸려면 관리자 등록이 필요합니다. 자동 설치·자동 query·자동 재시도·자동 터널·예약·모델 교체 기능은 없습니다.

관리자가 이미 유지 중인 Team 서비스를 등록한 경우에는 정확한 기존 실행 신원을 확인한 뒤 같은 주소만 엽니다. 이 연결 모드의 Stop은 관리자 소유 서비스를 종료하지 않습니다. 독립 실행 모드는 이 패키지가 새로 만든 정확한 Team 세션에만 종료를 요청합니다. / Khi được đăng ký để kết nối dịch vụ Team đang chạy, Start chỉ mở đúng dịch vụ đã xác minh; Stop không dừng dịch vụ do quản trị viên sở hữu. Chế độ độc lập chỉ yêu cầu dừng phiên do gói này tạo.

## 지원 범위와 실제 측정 / Phạm vi và phép đo

| 선택 | 지원하는 검사 | 보존된 측정과 한계 |
|---|---|---|
| Thread | 원본 RGB PNG 2448×2048에서 작업자가 확정한 의심 ROI의 두 유형 비교. 각 방향 25% 문맥 사용 | 노출된 원 GT ROI27에서 26/27, macro F1 0.9610은 **원 GT 영역 조건부** 측정입니다. 작업자 ROI나 자동 위치 검출부터의 전체 성능으로 해석하지 않습니다. 동봉 사진의 실제 검사 1회는 별도 기능 확인입니다. |
| Surface | 원본 RGB PNG 2448×2048 전체 ROI 1개, 기존 native1024 9타일의 이미지 판정·의심 위치. 유형·확률 없음 | 노출 DEV32(불량12·정상20): TP3/FN9/FP0/TN20. 원 GT20개 중 위치2, 예측3개 중2(IoU0.5·1:1). 현장 목표 미달이며 성공 예시가 이를 대체하지 않습니다. |
| Team AMF·ANMF | 원 등록 촬영 형상·크기의 전체 사진, 기존 DINOv2 ViT-S/14 및 AMF/ANMF별 원 head·원 기준의 이미지 판정/semantic map | AMF·ANMF 각 1장의 기존 사설 기능 검사에서 원 점수·원 기준 판정 일치를 확인한 기록을 보존합니다. 정확도·현장 자격 평가가 아닙니다. semantic map은 검증된 instance 박스가 아니며 유형·원인 확률을 제공하지 않습니다. 사설 예시·가중치·원 데이터는 동봉하지 않습니다. |

Không cộng kết quả khác điều kiện thành một độ chính xác chung. Thread chỉ đo có điều kiện trên ROI GT; Surface chưa đạt mục tiêu công nghiệp; hai trường hợp Team chỉ xác nhận hoạt động, không phải đánh giá độ chính xác. Điểm thô không phải xác suất. Mô hình và chính sách gốc không bị thay thế.

모든 원 모델·R18/A512·기존 최고 결과는 보존합니다. 이 입구는 선택한 서비스만 시작하며 과거 모델을 다시 평가하거나 양자화하지 않습니다. 저장된 시연 화면은 새 실시간 추론이 아닙니다. 상시 외부 URL·공개 방문자 격리·재부팅 복구는 별도 배포 수용 범위이며 이 ZIP만으로 완료되지 않습니다.

## 동봉 사진과 시연 / Ảnh mẫu

- [Thread 사진별 안내](products/thread/samples/README.md): `Thread-demo.png`, 원본 픽셀 X=1086, Y=926, 폭=187, 높이=59를 확인·저장·확정합니다. 보존된 결과는 나사산에만 있는 결함 유형입니다. 자동 위치 검출 예시가 아닙니다.
- [Surface 사진별 안내](products/surface/samples/README.md): `Surface-demo.png`, 전체 X=0, Y=0, 폭=2448, 높이=2048을 저장·확정합니다. 보존된 결과는 가공 림 아래쪽의 의심 위치 1개입니다. 사진을 바꾸면 동일 결과를 보장하지 않습니다.
- Team에는 회사 원본·사설 예시를 넣지 않습니다. 관리자가 허용한 원 촬영 규격의 사용자 사진을 등록하고 AMF/ANMF 품목과 기준 버전을 직접 선택합니다.

사진은 **SoliDAIR Defect Detection Dataset for UC CIE**, Panagiota Moraiti(Tech Hive Labs), Panagiotis Mavridis(TWI-Hellas), 2026-06-11, [Zenodo 20644228](https://zenodo.org/records/20644228), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)입니다. 원 PNG는 바이트 변경 없이 파일명만 바꿨습니다. 원본·출처·라이선스 전문은 각 제품 `samples`에 유지합니다. 화면 안내는 해당 공개 사진을 UI 안에 배치하고 ROI/측정 위치·작업자 의견을 표시한 파생 화면이며 출처와 변경 내용을 각 그림에 적습니다. 코드·UI·공식 로고/상표의 별도 권리는 해당 권리자에게 남습니다. 출처 제공자의 제품 보증·후원을 의미하지 않습니다. Casting ND 파생 사진과 회사 원본은 배포하지 않습니다.

Ảnh gốc SoliDAIR được giữ nguyên byte, chỉ đổi tên. Giữ tác giả, nguồn và CC BY-SA 4.0 trong từng thư mục samples. Ảnh màn hình có thêm UI/ROI/kết quả/ý kiến người vận hành, được ghi rõ thay đổi. Quyền riêng của mã, giao diện và nhãn hiệu vẫn thuộc chủ sở hữu; không hàm ý tác giả dữ liệu bảo chứng sản phẩm.

## 구성 파일 역할 / Vai trò tệp

`Setup.cmd`는 설치 등록, `Start.cmd`는 제품 선택·준비 확인, `Stop.cmd`는 선택한 소유 세션의 정리를 요청합니다. `product_release_launcher_v12.ps1`는 이 세 작업만 연결합니다. 제품별 `products/thread`, `products/surface`는 기존 수용 패키지 바이트를 보존하고, Team의 소유 parent·API·실행·보고서 코드는 `service-source/team`에 선택 동봉합니다. [실제 파일별 역할·SHA](service-source/README.md)와 제품별 서비스 소스 안내를 참고하십시오. 이 소스 스냅샷은 별도 설치된 실행 환경을 대체하지 않습니다.

Luồng thực tế: **trình duyệt → API/nhật ký ROI → đầu vào đã xác nhận → runner có bảo vệ tài nguyên → mô hình gốc → xác minh thu dọn → kết quả/báo cáo/lịch sử**. Các tệp dịch vụ đi kèm phục vụ kiểm tra mã tương ứng; môi trường và tài sản mô hình vẫn được quản trị riêng.
