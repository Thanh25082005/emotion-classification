<div align="center">

# Emora — Nhận diện cảm xúc khuôn mặt realtime

**Phát hiện khuôn mặt và phân loại 7 cảm xúc theo thời gian thực — từ webcam, ảnh hoặc video — chạy hoàn toàn trên máy của bạn.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.128-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![ONNX Runtime](https://img.shields.io/badge/ONNX_Runtime-1.23-005CED?logo=onnx&logoColor=white)
![YOLOv8](https://img.shields.io/badge/YOLOv8n-face-111?logo=yolo)
[![CI](https://github.com/Thanh25082005/emotion-classification/actions/workflows/ci.yml/badge.svg)](https://github.com/Thanh25082005/emotion-classification/actions/workflows/ci.yml)

[Bắt đầu nhanh](#-bắt-đầu-nhanh) ·
[Kiến trúc](#-kiến-trúc-tổng-thể) ·
[Cấu hình](#-cấu-hình-môi-trường) ·
[Tài liệu](docs/README.md) ·
[Lộ trình](#-lộ-trình)

</div>

---

## 📖 Giới thiệu

Emora là một ứng dụng web kết hợp **thị giác máy tính** và **khai thác dữ liệu ảnh**. Hệ thống dùng hai mô hình nối tiếp:

1. **YOLOv8n**: tìm vị trí mọi khuôn mặt trong khung hình (huấn luyện trên WIDER FACE).
2. **EfficientNet-B2**: phân loại vùng mặt vào 7 cảm xúc — `angry`, `disgust`, `fear`, `happy`, `neutral`, `sad`, `surprise` (huấn luyện trên FER2013 với Weighted Cross-Entropy và tập val tách riêng).

Cả hai mô hình được xuất sang **ONNX** và chạy bằng **ONNX Runtime** ngay trong tiến trình backend, tự chọn phần cứng phù hợp (NVIDIA CUDA → Intel OpenVINO → CPU). Kết quả không chỉ là nhãn của từng ảnh mà còn là **dữ liệu có thể khai thác**: lịch sử cảm xúc theo người dùng, dòng thời gian cảm xúc của video, file CSV để phân tích tiếp.

> **Mục tiêu:** một bản demo hoàn chỉnh, chạy local, không cần GPU, không gửi ảnh ra ngoài — phù hợp cho đồ án, nghiên cứu và trình diễn.

| | |
|---|---|
| 🧠 **Mô hình** | YOLOv8n (phát hiện) + EfficientNet-B2 (phân loại), ONNX |
| 🎯 **Độ chính xác** | Phát hiện mặt: AP@0.5 **0,652** trên WIDER FACE val (Haar: 0,136) · Cảm xúc: FER2013 test **69,9%** acc / Macro-F1 **0,686**, RAF-DB (ngoài miền) 65,1% — chi tiết ở [docs/05](docs/05-bao-cao-thuc-nghiem.md) |
| ⚡ **Hiệu năng** | ~221 ms / khung 1280×720 có 1 khuôn mặt ≈ **4,5 fps chỉ với CPU** (Intel i7-1255U, đo trên video RAVDESS 1.620 khung) |
| 🔒 **Riêng tư** | Ảnh và video **không bao giờ được lưu**, chỉ lưu nhãn đã trích xuất |
| 🖥️ **Triển khai** | Một máy, `localhost`, SQLite — hoặc `docker compose up` |

---

## ✨ Tính năng chính

### Nhận diện
- **Webcam realtime qua WebSocket**: box khuôn mặt + nhãn + độ tin cậy, kèm **xác suất cả 7 lớp** cho mỗi khuôn mặt.
- **Phân tích ảnh tĩnh**: mọi khuôn mặt trong ảnh, mỗi mặt có ảnh cắt nhỏ và phân bố xác suất riêng.
- **Phân tích video** (≤ 60 giây, ≤ 50 MB): lấy mẫu 1 khung hình/giây, trả về dòng thời gian và cảm xúc nổi trội.

### Khai thác dữ liệu
- **Ghi log theo cửa sổ thời gian**: tối đa 1 bản ghi / 2 giây / kết nối (cảm xúc xuất hiện nhiều nhất + confidence trung bình), không ghi từng khung hình.
- **Thống kê theo người dùng**: phân bố cảm xúc, cảm xúc nổi bật, tỉ lệ tích cực.
- **Xuất CSV** (`ts, emotion, confidence`) để phân tích bằng pandas hoặc Excel.

### Kỹ thuật
- **Không bao giờ dồn trễ**: client chỉ gửi khung mới khi đã nhận kết quả khung trước (back-pressure); server luôn xử lý **khung mới nhất** và bỏ khung cũ.
- **Box mượt 60 fps**: client nội suy vị trí box giữa các kết quả, dù model chỉ chạy khoảng 4–6 fps trên CPU.
- **Nạp model một lần** lúc khởi động; suy luận chạy trong threadpool nên không chặn event loop.
- **Xác thực JWT** cho cả REST và WebSocket; mật khẩu băm bằng bcrypt.

### Giao diện
- Giao diện tối với sidebar, chuyển trang mượt, tôn trọng thiết lập `prefers-reduced-motion`, responsive tới 390px.
- Các trang: **Trang chủ**, **Đăng nhập**, **Trực tiếp** (`/live`), **Phân tích** (`/analyze`), **Thống kê** (`/history`).

---

## 🏗️ Kiến trúc tổng thể

### Thành phần hệ thống

```mermaid
flowchart LR
    subgraph Browser["🌐 Trình duyệt · localhost:5173"]
        UI["React + Vite<br/>Tailwind · Motion · Recharts"]
    end

    subgraph Backend["⚙️ Backend FastAPI · localhost:8000"]
        API["REST /api<br/>auth · detect · logs · export"]
        WS["WebSocket /ws/emotion"]
        SVC["services/inference.py<br/>EmotionPipeline (singleton)"]
        VID["services/video.py<br/>lấy mẫu 1 fps"]
        DB[("SQLite<br/>users · emotion_logs")]
    end

    subgraph AI["🧠 ai-service/"]
        YOLO["face_yolo.onnx<br/>YOLOv8n"]
        EFF["emotion_effnet.onnx<br/>EfficientNet-B2"]
    end

    UI -- "HTTP JSON / multipart" --> API
    UI -- "JPEG nhị phân ⇄ JSON" --> WS
    API --> SVC
    API --> VID --> SVC
    WS --> SVC
    API <--> DB
    WS -- "log mỗi ≤2s" --> DB
    SVC --> YOLO
    SVC --> EFF
```

Inference chạy **trong cùng tiến trình** với backend: gọi hàm trực tiếp, không qua mạng, không có microservice riêng.

### Pipeline suy luận

```mermaid
flowchart LR
    A["Ảnh BGR<br/>H×W×3"] --> B["YOLOv8n ONNX<br/>letterbox 640 · NMS · conf ≥ 0.4"]
    B --> C["Cắt ROI<br/>từng khuôn mặt"]
    C --> D["Tiền xử lý<br/>xám → 3 kênh · 260×260 · /255 · chuẩn hoá ImageNet"]
    D --> E["EfficientNet-B2 ONNX<br/>7 logits"]
    E --> F["Softmax → argmax"]
    F --> G["{box, emotion, score, probs}"]
```

### Luồng realtime

```mermaid
sequenceDiagram
    autonumber
    participant B as Trình duyệt
    participant S as FastAPI /ws/emotion
    participant P as EmotionPipeline
    participant D as SQLite

    B->>S: Kết nối ?token=JWT
    alt token sai hoặc thiếu
        S-->>B: close(1008)
    end
    loop Mỗi khi khung trước đã có kết quả
        B->>S: JPEG (binary)
        S->>P: predict(frame mới nhất) trong threadpool
        P-->>S: [{box, emotion, score, probs}]
        S-->>B: {"faces": [...], "ts": ms}
        opt Đã qua ≥ 2 giây
            S->>D: INSERT cảm xúc nổi trội + confidence TB
        end
    end
```

### Mô hình dữ liệu

```mermaid
erDiagram
    users ||--o{ emotion_logs : "ghi"
    users {
        int id PK
        string username UK
        string password_hash
        string created_at
    }
    emotion_logs {
        int id PK
        int user_id FK
        string ts
        string emotion
        float confidence
    }
```

---

## 🚀 Bắt đầu nhanh

Cách nhanh nhất là dùng Docker:

```bash
git clone https://github.com/Thanh25082005/emotion-classification.git
cd emotion-classification
export SECRET_KEY="$(openssl rand -hex 32)"
docker compose up --build
```

Mở **http://localhost:5173** → **Mở demo** → đăng ký tài khoản → cho phép webcam. Xong.

---

## 📦 Cài đặt

### Yêu cầu

| Công cụ | Phiên bản | Ghi chú |
|---|---|---|
| Python | **3.12** | Backend + AI |
| Node.js | **≥ 18** | Frontend (Vite 5) |
| Docker + Compose | tuỳ chọn | Chạy toàn bộ bằng một lệnh |
| GPU | **không bắt buộc** | Có NVIDIA thì tự dùng CUDA |

Trọng số mô hình (`.pt`, `.pth`) và bản ONNX (`.onnx`, `.onnx.data`) **đã có sẵn** trong `ai-service/models/`, không cần tải thêm.

### 1. Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate

# --extra-index-url: cài PyTorch bản CPU (~200 MB) thay vì bản CUDA (vài GB)
pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt

cp .env.example .env                  # rồi đổi SECRET_KEY
```

> PyTorch chỉ cần cho `ultralytics` nạp mô hình YOLO; phần suy luận chạy bằng ONNX Runtime.

**Chọn ONNX Runtime theo phần cứng** (tuỳ chọn, mã tự lùi về CPU nếu không dùng được):

| Máy | Lệnh |
|---|---|
| CPU (mặc định) | có sẵn trong `requirements.txt` |
| Intel (tối ưu) | `pip uninstall -y onnxruntime && pip install onnxruntime-openvino` |
| NVIDIA GPU | `pip uninstall -y onnxruntime && pip install onnxruntime-gpu` |

### 2. Frontend

```bash
cd frontend
npm install
cp .env.example .env                  # chỉ cần khi đổi địa chỉ backend
```

---

## ▶️ Chạy dự án

### Môi trường phát triển

Mở 2 terminal:

```bash
# Terminal 1 — backend (http://localhost:8000)
cd backend && source .venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

```bash
# Terminal 2 — frontend (http://localhost:5173)
cd frontend
npm run dev
```

Lần khởi động đầu, backend tạo bảng SQLite và nạp 2 mô hình. Log in ra execution provider đang dùng, ví dụ `ONNX Runtime providers: ['CPUExecutionProvider']`.

| URL | Nội dung |
|---|---|
| http://localhost:5173 | Giao diện web |
| http://localhost:8000/docs | Swagger UI — thử API trực tiếp |
| http://localhost:8000/api/health | Health check → `{"status":"ok"}` |

### Docker Compose

```bash
export SECRET_KEY="chuoi-ngau-nhien-dai"
docker compose up --build
```

Webcam chạy trên trình duyệt của máy host nên **không cần** gắn thiết bị vào container. Dữ liệu SQLite nằm trong volume `backend_data`.

### Ví dụ gọi API

```bash
API=http://localhost:8000/api

# Đăng ký + đăng nhập
curl -X POST $API/auth/register -H 'Content-Type: application/json' \
     -d '{"username":"demo","password":"demo1234"}'
TOKEN=$(curl -s -X POST $API/auth/login -H 'Content-Type: application/json' \
     -d '{"username":"demo","password":"demo1234"}' | jq -r .access_token)

# Phân tích ảnh
curl -H "Authorization: Bearer $TOKEN" -F file=@anh.jpg $API/detect/image
```

```json
{
  "faces": [
    {
      "box": [916, 99, 1055, 277],
      "emotion": "neutral",
      "score": 0.8917,
      "probs": { "angry": 0.0022, "disgust": 0.0, "fear": 0.0004, "happy": 0.0937,
                 "neutral": 0.8917, "sad": 0.012, "surprise": 0.0 }
    }
  ],
  "width": 1280,
  "height": 720
}
```

<details>
<summary><b>Bảng API đầy đủ</b></summary>

| Method | Đường dẫn | Auth | Mô tả |
|---|---|:---:|---|
| `GET` | `/api/health` | — | Health check |
| `POST` | `/api/auth/register` | — | `{username, password}` → `201` · `409` nếu trùng |
| `POST` | `/api/auth/login` | — | → `{access_token, token_type}` · `401` |
| `GET` | `/api/auth/me` | ✅ | Thông tin user hiện tại |
| `POST` | `/api/detect/image` | ✅ | multipart `file` → `{faces, width, height}` |
| `POST` | `/api/detect/video` | ✅ | multipart `file` → `{frames_analyzed, duration_sec, timeline, summary}` |
| `GET` | `/api/logs/stats` | ✅ | `{counts, total}` |
| `GET` | `/api/logs/export.csv` | ✅ | CSV `ts,emotion,confidence` |
| `WS` | `/ws/emotion?token=` | ✅ | Gửi JPEG nhị phân → nhận `{faces, ts}` |

Hợp đồng chi tiết: [docs/01-dac-ta-he-thong.md](docs/01-dac-ta-he-thong.md).
</details>

### Kiểm thử

```bash
cd backend
python -m pytest -v                    # health, auth, WebSocket hợp lệ / token sai

# Cần backend đang chạy:
python scripts/e2e_auth.py             # luồng auth + WebSocket end-to-end
python scripts/e2e_logs.py             # ghi log theo mẫu + /logs/stats

# Chỉ lõi AI, không cần server:
python ../ai-service/test_image.py duong/dan/anh.jpg
```

---

## ⚙️ Cấu hình môi trường

### Backend — `backend/.env`

| Biến | Mặc định | Mô tả |
|---|---|---|
| `SECRET_KEY` | `dev-secret-…` | **Bắt buộc đổi.** Khoá ký JWT. Tạo bằng `openssl rand -hex 32` |
| `ALGORITHM` | `HS256` | Thuật toán JWT |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | Hạn token (phút) |
| `DB_URL` | `sqlite:///<repo>/emotion.db` | Chuỗi kết nối SQLAlchemy |
| `YOLO_ONNX` | `ai-service/models/face_yolo.onnx` | Đường dẫn model phát hiện |
| `EFFNET_ONNX` | `ai-service/models/emotion_effnet.onnx` | Đường dẫn model phân loại (`.onnx.data` phải nằm cùng thư mục) |
| `CONF` | `0.4` | Ngưỡng tin cậy của YOLO. Hạ xuống nếu bị sót mặt, tăng lên nếu nhận nhầm |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Danh sách origin, cách nhau bằng dấu phẩy |

```dotenv
# backend/.env
SECRET_KEY=9f2c...thay-bang-chuoi-ngau-nhien
DB_URL=sqlite:///./emotion.db
CONF=0.4
CORS_ORIGINS=http://localhost:5173
```

### Frontend — `frontend/.env`

| Biến | Mặc định | Mô tả |
|---|---|---|
| `VITE_API_URL` | `http://localhost:8000/api` | Gốc REST API |
| `VITE_WS_URL` | `ws://localhost:8000` | Gốc WebSocket |

> Trình duyệt chỉ cho mở webcam trên `localhost` hoặc HTTPS. Khi chạy trên máy khác, cần đặt sau reverse proxy có TLS và dùng `wss://`.

---

## 📁 Cấu trúc thư mục

```
emotion-classification/
├── ai-service/                     # Lõi AI — không phụ thuộc web
│   ├── realtime_emotion.py         # EmotionPipeline: detect → crop → classify
│   ├── export_to_onnx.py           # .pt / .pth → .onnx
│   ├── test_image.py               # chạy thử pipeline trên 1 ảnh
│   ├── notebooks/                  # notebook huấn luyện (Kaggle)
│   │   ├── yolo-dectection.ipynb   #   YOLOv8n trên WIDER FACE
│   │   └── efficientnet-b02.ipynb  #   EfficientNet-B2 trên FER2013
│   ├── experiments/                # thực nghiệm so sánh (train lại, Haar vs YOLO, benchmark realtime)
│   │   ├── results/                #   số liệu gốc: JSON, log từng epoch, đường học, ma trận nhầm lẫn
│   │   └── checkpoints/            #   checkpoint thực nghiệm (không đưa vào git)
│   └── models/                     # trọng số gốc + ONNX dùng khi chạy
├── backend/
│   ├── app/
│   │   ├── api/                    # REST: auth, detect, logs, export, health
│   │   ├── websocket/              # /ws/emotion (producer/consumer)
│   │   ├── services/               # inference (singleton), video (lấy mẫu)
│   │   ├── core/                   # config (.env), security (JWT, bcrypt)
│   │   ├── db/ models/ schemas/    # SQLAlchemy + Pydantic
│   │   └── main.py                 # khởi tạo app, lifespan nạp model
│   ├── tests/                      # pytest (chạy in-process)
│   ├── scripts/                    # test e2e (cần server đang chạy)
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── pages/                  # Landing, Login, Live, Analyze, History
│       ├── components/             # AppShell, WebcamView, ProbBars, …
│       │   └── ui/                 # Button, Card, Segmented, AnimatedNumber, …
│       ├── lib/                    # emotions.js (màu/nhãn), drawFace.js (canvas)
│       ├── services/               # api.js (axios), ws.js (WebSocket)
│       ├── stores/                 # zustand: auth
│       └── routes/                 # router + bảo vệ route
├── docs/                           # Đặc tả + báo cáo khai thác dữ liệu ảnh (.md)
├── docker-compose.yml
└── README.md
```

### Tài liệu

| Tài liệu | Nội dung |
|---|---|
| [01 · Đặc tả hệ thống](docs/01-dac-ta-he-thong.md) | Yêu cầu, kiến trúc, API, CSDL |
| [02 · Dữ liệu ảnh](docs/02-du-lieu-anh.md) | FER2013, WIDER FACE: cấu trúc, phân bố lớp, vấn đề |
| [03 · Quy trình khai thác](docs/03-quy-trinh-khai-thac-du-lieu-anh.md) | Quy trình KDD áp dụng cho ảnh |
| [04 · Kỹ thuật](docs/04-ky-thuat-khai-thac.md) | Tiền xử lý, augmentation, YOLO, EfficientNet, ONNX |
| [05 · Báo cáo thực nghiệm](docs/05-bao-cao-thuc-nghiem.md) | Kết quả đo, hạn chế, hướng cải tiến |
| [06 · Chạy & test](docs/06-huong-dan-chay-va-test.md) | Kịch bản test UI |
| [07 · Dữ liệu khi huấn luyện](docs/07-khai-thac-du-lieu-khi-huan-luyen.md) | Phân tích từng cell notebook |

---

## 🧪 Huấn luyện lại mô hình

```mermaid
flowchart LR
    N1["yolo-dectection.ipynb"] --> W1["best.pt"]
    N2["experiments/train_classifier.py<br/>(lượt effnet_B, Kaggle GPU)"] --> W2["efficientnet_b2_fer2013.pth"]
    W1 & W2 --> X["export_to_onnx.py"]
    X --> O1["face_yolo.onnx"]
    X --> O2["emotion_effnet.onnx<br/>+ .onnx.data"]
    O1 & O2 --> T["test_image.py ✔"]
```

```bash
pip install ultralytics torch torchvision onnx onnxscript
python ai-service/export_to_onnx.py \
  --yolo ai-service/models/best.pt \
  --effnet ai-service/models/efficientnet_b2_fer2013.pth \
  --yolo-out ai-service/models/face_yolo.onnx \
  --effnet-out ai-service/models/emotion_effnet.onnx
```

> ⚠️ **Thứ tự nhãn** phải khớp với `ImageFolder.classes` lúc train: `angry, disgust, fear, happy, neutral, sad, surprise`. Lệch thứ tự thì model vẫn đoán đúng nhưng hiển thị sai tên cảm xúc. Chi tiết xem [docs/07](docs/07-khai-thac-du-lieu-khi-huan-luyen.md).

---

## 🛠️ Xử lý sự cố

| Triệu chứng | Nguyên nhân / cách sửa |
|---|---|
| WebSocket đóng ngay với mã `1008` | Token hết hạn hoặc sai → đăng nhập lại |
| Không thấy box trên webcam | Thiếu sáng / mặt nghiêng → hạ `CONF`; kiểm tra provider trong log |
| Webcam không bật | Chỉ chạy trên `localhost` hoặc HTTPS; kiểm tra quyền camera của trình duyệt |
| `bcrypt` lỗi version với passlib | Giữ đúng `bcrypt==4.0.1` |
| `ModuleNotFoundError: onnxscript` khi export | `pip install onnxscript` |
| Lỗi nạp `emotion_effnet.onnx` | `.onnx` và `.onnx.data` phải nằm cùng thư mục |

---

## 🤝 Đóng góp

Mọi đóng góp đều được hoan nghênh — sửa lỗi, cải thiện mô hình, tài liệu hay giao diện.

### Quy trình

1. **Fork** repo và tạo nhánh từ `main`:
   ```bash
   git checkout -b feat/ten-tinh-nang
   ```
2. **Viết code + test.** Tính năng backend mới phải có test trong `backend/tests/`.
3. **Kiểm tra trước khi đẩy:**
   ```bash
   cd backend && python -m pytest -q
   cd ../frontend && npm run build
   ```
4. **Commit** theo [Conventional Commits](https://www.conventionalcommits.org/):
   ```
   feat(api): them endpoint xuat JSON
   fix(ui): sua box lech khi doi kich thuoc cua so
   docs: cap nhat huong dan cai dat
   ```
   Loại commit: `feat` · `fix` · `perf` · `refactor` · `docs` · `style` · `test` · `chore`.
5. **Mở Pull Request**: mô tả thay đổi, cách test, và ảnh chụp nếu có thay đổi giao diện.

### Quy ước

- **Không đổi hợp đồng API** (`{box, emotion, score, probs}`, mã đóng `1008`…) mà không cập nhật [docs/01](docs/01-dac-ta-he-thong.md) và test.
- **Tiền xử lý ảnh** trong `preprocess_face()` phải luôn khớp với lúc train.
- **Không commit** file `.env`, `*.db`, `node_modules/`, `.venv/`.
- Màu và nhãn cảm xúc chỉ khai báo ở `frontend/src/lib/emotions.js`.

---

## 📄 Giấy phép

Dự án **chưa có file `LICENSE`**. Cho tới khi nhóm chọn và thêm giấy phép, mặc định mọi quyền thuộc về tác giả.

> ⚖️ **Lưu ý:** dự án dùng [Ultralytics](https://github.com/ultralytics/ultralytics), thư viện theo giấy phép **AGPL-3.0**. Nếu phân phối phần mềm này hoặc cung cấp nó như một dịch vụ mạng, bạn cần tuân thủ AGPL-3.0, tức là công khai mã nguồn. Muốn dùng giấy phép khác thì cần [giấy phép thương mại của Ultralytics](https://www.ultralytics.com/license) hoặc thay thế phần hậu xử lý YOLO bằng mã thuần ONNX Runtime.
>
> Bộ dữ liệu FER2013 và WIDER FACE có điều khoản sử dụng riêng, chủ yếu cho mục đích nghiên cứu.

---

## 🗺️ Lộ trình

### ✅ Đã hoàn thành
- [x] Pipeline YOLOv8n + EfficientNet-B2 trên ONNX Runtime, tự chọn phần cứng
- [x] Realtime qua WebSocket với back-pressure và latest-frame-wins
- [x] Phân tích ảnh / video, thống kê, xuất CSV
- [x] Xác suất đủ 7 lớp cho mỗi khuôn mặt
- [x] Giao diện demo mới: nội suy box 60 fps, responsive
- [x] Bộ tài liệu đặc tả + báo cáo khai thác dữ liệu ảnh

### 🔜 Ngắn hạn — chất lượng mô hình
- [x] Tách tập validation riêng; báo cáo F1 macro + ma trận nhầm lẫn
- [x] Xử lý mất cân bằng lớp (Weighted Cross-Entropy)
- [x] Thực nghiệm so sánh: Haar vs YOLO, CNN tự xây vs EfficientNet-B2, augmentation, trọng số lớp, màu vs xám (`ai-service/experiments/`)
- [x] Khớp miền dữ liệu: chuyển ROI sang ảnh xám như lúc train
- [x] Cắt khuôn mặt theo hình vuông cùng tâm box (box YOLO cao ~1,4× bề rộng); lề ×1,1–1,2 đã thử, không tốt hơn
- [ ] Hạ NMS IoU của YOLO về 0,5 để bỏ box trùng trên cùng một mặt (cần đo lại AP trên WIDER val)

### 🔭 Trung hạn — hiệu năng & sản phẩm
- [ ] Gom mọi khuôn mặt trong 1 khung thành 1 batch cho EfficientNet
- [ ] Làm mượt xác suất theo thời gian ở phía client
- [ ] Lịch sử theo ngày/giờ trên trang Thống kê
- [ ] Xử lý video bất đồng bộ (job queue) cho video dài hơn 60 giây
- [ ] CI: chạy pytest + build frontend trên mỗi Pull Request

### 🌱 Dài hạn
- [ ] Bỏ phụ thuộc PyTorch/Ultralytics khi chạy (hậu xử lý YOLO thuần ONNX)
- [ ] Chạy suy luận ngay trên trình duyệt (ONNX Runtime Web / WebGPU)
- [ ] Hỗ trợ PostgreSQL cho triển khai nhiều người dùng

---

## 👥 Nhóm phát triển

| | Vai trò |
|---|---|
| **Thanh** · [@Thanh25082005](https://github.com/Thanh25082005) | Kiến trúc, backend, giao diện, tài liệu |
| **Khánh** · [@khanhkhmt](https://github.com/khanhkhmt) | Tổ chức mô hình, Docker |

<div align="center">
<sub>Được xây dựng với FastAPI · React · ONNX Runtime · YOLOv8 · EfficientNet</sub>
</div>
