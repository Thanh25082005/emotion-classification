# 01 — Đặc tả hệ thống (Spec)

## 1. Mục tiêu

Xây dựng ứng dụng web chạy local, nhận ảnh khuôn mặt (webcam realtime, ảnh tĩnh, video ngắn), **phát hiện khuôn mặt** và **phân loại 7 cảm xúc** (angry, disgust, fear, happy, neutral, sad, surprise), đồng thời **lưu và thống kê** lịch sử cảm xúc của từng người dùng.

Bài toán khai thác dữ liệu ảnh gồm 2 tầng:

1. **Phát hiện đối tượng** (object detection) — tìm vị trí khuôn mặt trong ảnh: YOLOv8n.
2. **Phân lớp ảnh** (image classification) — gán nhãn cảm xúc cho vùng mặt đã cắt: EfficientNet-B2.

Đầu ra cuối cùng không chỉ là nhãn từng ảnh mà là **tri thức tổng hợp**: phân bố cảm xúc theo người dùng, timeline cảm xúc trong video, file CSV để phân tích tiếp.

## 2. Phạm vi

| Trong phạm vi | Ngoài phạm vi |
|---|---|
| Chạy trên 1 máy (localhost) | Triển khai cloud, nhiều người dùng đồng thời quy mô lớn |
| CPU / NVIDIA CUDA / Intel OpenVINO (tự chọn) | Huấn luyện lại model trong ứng dụng |
| Ảnh JPG/PNG, video ≤ 60 giây, ≤ 50 MB | Video dài, stream RTSP |
| SQLite | PostgreSQL / Redis |

## 3. Yêu cầu chức năng

| Mã | Chức năng | Mô tả | Trang UI |
|---|---|---|---|
| F0 | Đăng ký / đăng nhập | Username + mật khẩu, JWT | `/login` |
| F1 | Realtime webcam | Gửi frame qua WebSocket, vẽ box + nhãn lên video | `/live` |
| F2 | Biểu đồ phiên | Timeline cảm xúc trong phiên webcam (chỉ phía client) | `/live` |
| F3 | Phân tích ảnh tĩnh | Upload ảnh → box + nhãn + điểm tin cậy cho mọi khuôn mặt | `/analyze` |
| F4 | Phân tích video | Upload video → lấy mẫu 1 frame/giây → timeline + cảm xúc nổi trội | `/analyze` |
| F5 | Lịch sử & thống kê | Đếm số lần mỗi cảm xúc của user | `/history` |
| F6 | Xuất CSV | Tải toàn bộ log cảm xúc của user (`ts, emotion, confidence`) | `/history` |

## 4. Yêu cầu phi chức năng

- **Độ trễ realtime:** client chỉ gửi frame kế tiếp khi đã nhận kết quả frame trước (back-pressure); server luôn xử lý **frame mới nhất**, bỏ frame cũ → không dồn trễ.
- **Nạp model 1 lần** lúc khởi động backend, dùng lại cho mọi request.
- **Không ghi log từng frame:** tối đa 1 bản ghi / 2 giây / kết nối (cảm xúc nổi trội của khoảng đó).
- **Bảo mật:** mật khẩu băm bcrypt; JWT HS256, hạn 24h; mọi API dữ liệu yêu cầu token; WebSocket xác thực trước khi xử lý frame (sai → đóng mã 1008).
- **Riêng tư:** ảnh/video **không được lưu** — chỉ xử lý trong bộ nhớ (video ghi file tạm rồi xoá ngay).
- **Di động phần cứng:** cùng một file `.onnx` chạy trên CPU/GPU/Intel.

## 5. Kiến trúc

```
┌──────────── Trình duyệt (localhost:5173) ────────────┐
│ React + Vite + Tailwind                               │
│  /live  : webcam → canvas → JPEG ──WS binary──┐       │
│  /analyze: upload ảnh/video ──REST multipart──┤       │
│  /history: thống kê + CSV ────REST JSON───────┤       │
└───────────────────────────────────────────────┼───────┘
                                                ▼
┌──────────── Backend FastAPI (localhost:8000) ─────────┐
│ api/ (auth, detect, logs, export, health)             │
│ websocket/emotion_ws.py  (producer/consumer frame)    │
│ services/inference.py ── singleton EmotionPipeline ───┼──► ai-service/realtime_emotion.py
│ services/video.py (lấy mẫu 1 fps)                     │       YOLO ONNX  → box mặt
│ db/ SQLite: users, emotion_logs                       │       EffNet ONNX → 7 xác suất
└───────────────────────────────────────────────────────┘
```

Inference chạy **trong cùng tiến trình** backend (gọi hàm trực tiếp), không qua mạng.

### Cấu trúc thư mục

```
emotion-classification/
├── ai-service/                 # Lõi AI (không phụ thuộc web)
│   ├── realtime_emotion.py     # EmotionPipeline: detect → crop → classify
│   ├── export_to_onnx.py       # .pt/.pth → .onnx
│   ├── test_image.py           # chạy thử pipeline trên 1 ảnh
│   ├── notebooks/              # notebook huấn luyện YOLO + EfficientNet
│   └── models/                 # trọng số gốc + ONNX dùng khi chạy
├── backend/
│   ├── app/                    # FastAPI: api/ websocket/ services/ core/ db/ models/ schemas/
│   ├── tests/                  # pytest (chạy in-process)
│   └── scripts/                # test e2e thủ công (cần server đang chạy)
├── frontend/                   # React (pages/ components/ services/ stores/ routes/ lib/)
├── docs/                       # Tài liệu .md (thư mục này)
├── docker-compose.yml
└── README.md
```

## 6. Hợp đồng API

### REST (prefix `/api`)

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| GET | `/health` | — | — | `{"status":"ok"}` |
| POST | `/auth/register` | — | `{username, password}` | `201 {id, username}` · `409` trùng |
| POST | `/auth/login` | — | `{username, password}` | `200 {access_token, token_type:"bearer"}` · `401` |
| GET | `/auth/me` | Bearer | — | `{id, username}` |
| POST | `/detect/image` | Bearer | multipart `file` | `{faces:[{box,emotion,score,probs}], width, height}` · `400` ảnh lỗi |
| POST | `/detect/video` | Bearer | multipart `file` (≤50MB, ≤60s) | `{frames_analyzed, duration_sec, timeline:[{t,emotion,score}], summary:{counts, dominant}}` · `400`/`413` |
| GET | `/logs/stats` | Bearer | — | `{counts:{emotion:n}, total}` |
| GET | `/logs/export.csv` | Bearer | — | `text/csv` cột `ts,emotion,confidence` |

`box = [x1, y1, x2, y2]` theo pixel của ảnh gốc; `score` ∈ [0,1] là xác suất softmax của lớp thắng; `probs` là xác suất của cả 7 lớp (tổng = 1).

### WebSocket `ws://localhost:8000/ws/emotion?token=<JWT>`

- Client → Server: **binary**, mỗi message là 1 ảnh JPEG.
- Server → Client: **text JSON** `{"faces":[{"box":[...],"emotion":"happy","score":0.93,"probs":{"angry":0.01,...}}],"ts":<ms>}`.
- Token truyền qua query vì trình duyệt không đặt được header trên WebSocket. Sai/thiếu → `close(1008)`.

## 7. Cơ sở dữ liệu (SQLite)

```
users(id PK, username UNIQUE, password_hash, created_at)
emotion_logs(id PK, user_id FK→users.id, ts DEFAULT now, emotion, confidence)
```

Mỗi bản ghi `emotion_logs` = cảm xúc xuất hiện nhiều nhất trong cửa sổ 2 giây + confidence trung bình của cảm xúc đó.

## 8. Ràng buộc kỹ thuật bắt buộc

1. Thứ tự nhãn phải đúng thứ tự `ImageFolder` lúc train (bảng chữ cái): `angry, disgust, fear, happy, neutral, sad, surprise`.
2. Tiền xử lý lúc chạy phải khớp lúc train: chuyển xám rồi nhân 3 kênh, resize 260×260, /255, chuẩn hoá mean/std ImageNet, NCHW.
3. `emotion_effnet.onnx` và `emotion_effnet.onnx.data` luôn nằm cùng thư mục (external data).
