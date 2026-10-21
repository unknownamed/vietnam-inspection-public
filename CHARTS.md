# Charts · 그래프 · Biểu đồ

한국어: 성능 그래프는 보존된 서로 다른 개발 평가이며 현재 모델 동일성·공장 자격을 인증하지 않습니다. 학습 그래프는 두 독립 실행의 실제 TRAIN 손실 각200점입니다. 목표·미측정·평가 분모를 함께 읽습니다. 데이터는 `docs/data/`, 확대용 SVG는 `docs/charts/`에 있습니다.

English: Performance charts summarize preserved, differently scoped development evaluations, not current-model identity or factory qualification. Training charts show all 200 actual TRAIN-loss points for each of two independent runs. Read targets, missing metrics and denominators together. Data: `docs/data/`; scalable SVG: `docs/charts/`.

Tiếng Việt: Biểu đồ chỉ số tóm tắt đánh giá phát triển đã lưu với phạm vi khác nhau, không chứng nhận đúng mô hình đang chạy hay nhà máy. Biểu đồ TRAIN gồm đủ 200 điểm loss thực của từng lần chạy độc lập. Đọc cùng mục tiêu, chỉ số chưa đo và mẫu số. Dữ liệu: `docs/data/`; SVG phóng to: `docs/charts/`.

## Optional chart reproduction · 선택적 재생성 · Vẽ lại tùy chọn

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-charts.txt
.venv/Scripts/python tools/render_charts.py
```

이 명령은 차트 도구 전용 독립 환경을 만들며 모델을 호출·적재·학습하지 않습니다. 기존 서비스의 환경에서 실행하지 않습니다.

These commands create a separate chart-only environment; no model loading, inference or training. Do not run them in an existing service environment.

Các lệnh tạo môi trường riêng chỉ để vẽ biểu đồ; không tải, suy luận hoặc huấn luyện mô hình. Không chạy trong môi trường của dịch vụ hiện có.
