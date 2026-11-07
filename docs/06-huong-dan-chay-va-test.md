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
| 1 | Mở http://localhost:5173 | Trang giới thiệu |
| 2 | `/login` → Đăng ký tài khoản → Đăng nhập | Vào được, navbar hiện username |
| 3 | `/live` → bật camera, cho phép quyền webcam | Box + nhãn cảm xúc + % trên mặt, timeline phiên cập nhật |
| 4 | `/analyze` → tab Ảnh → kéo thả ảnh có mặt người | Box + nhãn vẽ đè lên ảnh, danh sách từng mặt |
| 5 | `/analyze` → tab Video → video ≤ 60 s | Timeline theo giây + cảm xúc nổi trội |
| 6 | `/history` | Biểu đồ phân bố cảm xúc (sau khi đã dùng `/live` vài giây) |
| 7 | `/history` → Xuất CSV | Tải `emotions.csv` |
| 8 | Đăng xuất rồi vào `/live` | Bị chuyển về `/login` |

Webcam chỉ hoạt động trên `localhost` hoặc HTTPS.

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
