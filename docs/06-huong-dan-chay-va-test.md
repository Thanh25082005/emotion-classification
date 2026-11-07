# 06 — Hướng dẫn chạy & test

## 1. Chạy local (không Docker)

### Backend — http://localhost:8000

```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
cp .env.example .env            # đổi SECRET_KEY
uvicorn app.main:app --port 8000
```

`--extra-index-url .../cpu` giúp cài torch bản CPU (~200 MB) thay vì bản CUDA (vài GB). Ultralytics cần torch để nạp YOLO; phần suy luận chạy bằng ONNX Runtime.

Kiểm tra: `curl http://localhost:8000/api/health` → `{"status":"ok"}`. API docs: http://localhost:8000/docs

### Frontend — http://localhost:5173

```bash
cd frontend
npm install
npm run dev
```

## 2. Chạy bằng Docker

```bash
export SECRET_KEY="chuoi-ngau-nhien-dai"
docker compose up --build
```

## 3. Kịch bản test trên UI

| # | Bước | Kết quả mong đợi |
|---|---|---|
| 1 | Mở http://localhost:5173 | Landing: hero có bản xem trước tự đổi biểu cảm, dải số liệu đếm chạy, pipeline 5 bước |
| 2 | **Mở demo** → tab **Đăng ký** → nhập tên + mật khẩu | Tự đăng nhập, vào `/live`; sidebar hiện tên user, chấm xanh "Backend hoạt động" |
| 3 | `/live` → cho phép webcam | Khung góc ngắm bám mặt mượt, nhãn + %, HUD hiện latency (ms) và fps; thẻ cảm xúc chủ đạo + vòng độ tin cậy; thanh xác suất 7 lớp chạy realtime; dải màu dòng thời gian |
| 4 | Bấm **Phiên mới** | Đồng hồ, lượt đo, dải màu về 0 |
| 5 | `/analyze` → **Ảnh** → kéo thả ảnh có người | Khung góc ngắm trên ảnh, mỗi khuôn mặt 1 thẻ (ảnh thu nhỏ + xác suất 7 lớp); rê chuột vào thẻ → làm nổi bật mặt đó |
| 6 | `/analyze` → **Video** → video ≤ 60 s (H.264/MP4) | Xem lại video, dải màu theo giây (bấm vạch → tua tới giây đó), biểu đồ độ tin cậy, KPI, phân bố |
| 7 | `/history` (sau khi dùng `/live` ≥ 10 giây) | 4 KPI, donut (rê chuột để xem từng cảm xúc), phân bố chi tiết |
| 8 | `/history` → **Xuất CSV** | Tải `emotions.csv` |
| 9 | Đăng xuất rồi vào `/live` | Bị chuyển về `/login` |
| 10 | Thu nhỏ cửa sổ < 1024px | Sidebar thành thanh trên + tab bar dưới |

Webcam chỉ hoạt động trên `localhost` hoặc HTTPS. Hệ điều hành bật "giảm chuyển động" thì hiệu ứng tự tắt.

### Cấu trúc giao diện (frontend/src)

| Thư mục | Nội dung |
|---|---|
| `components/ui/` | Khối dựng: `Button`, `Card`, `Segmented`, `AnimatedNumber`, `PageHeader`, `Logo` |
| `components/` | `AppShell` (sidebar + tab bar), `WebcamView` (nội suy box 60 fps), `ProbBars`, `ConfidenceRing`, `EmotionRibbon`, `EmotionTimeline`, `UploadDropzone`, `HeroPreview` |
| `lib/` | `emotions.js` (màu/nhãn 7 cảm xúc), `drawFace.js` (vẽ khung + nhãn lên canvas) |
| `pages/` | `Landing`, `Login`, `Live`, `Analyze`, `History` |

## 4. Test tự động

```bash
cd backend
python -m pytest -v                       # 4 test, chạy in-process, tự nạp model

# Cần backend đang chạy ở cổng 8000:
python scripts/e2e_auth.py                # auth + WebSocket
python scripts/e2e_logs.py                # ghi log theo mẫu + /logs/stats

# Chỉ lõi AI, không cần server:
python ../ai-service/test_image.py [anh.jpg]
```

## 5. Sự cố thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| WS đóng ngay mã 1008 | Token hết hạn → đăng nhập lại |
| Không thấy box | Đủ sáng, mặt chính diện; hạ `CONF` trong `backend/.env` |
| `bcrypt` lỗi với passlib | Giữ `bcrypt==4.0.1` |
| Thiếu `emotion_effnet.onnx.data` | File `.onnx` và `.onnx.data` phải cùng thư mục |
