# 03 — Quy trình khai thác dữ liệu ảnh

Dự án đi theo quy trình khai thác tri thức (KDD / CRISP-DM) áp dụng cho dữ liệu ảnh. Mỗi bước dưới đây ghi rõ **làm gì**, **làm ở đâu trong code**, và **tại sao**.

```
 (1) Hiểu bài toán
        │
 (2) Thu thập dữ liệu ảnh ──── FER2013, WIDER FACE (Kaggle)
        │
 (3) Khảo sát & làm sạch ───── phân bố lớp, định dạng nhãn, chia tập
        │
 (4) Tiền xử lý & tăng cường ─ resize, chuẩn hoá, flip/rotate/jitter
        │
 (5) Trích chọn đặc trưng + học mô hình
        │     ├─ YOLOv8n  : phát hiện mặt (CSPDarknet + PAN, anchor-free)
        │     └─ EffNet-B2: phân lớp cảm xúc (transfer learning ImageNet)
        │
 (6) Đánh giá ──────────────── mAP/P/R (detector); loss/accuracy (classifier)
        │
 (7) Đóng gói & triển khai ─── ONNX + ONNX Runtime, FastAPI, WebSocket
        │
 (8) Khai thác khi vận hành ── detect → crop → classify → gộp theo thời gian
        │
 (9) Tri thức đầu ra ───────── thống kê theo user, timeline video, CSV
```

## Bước 1 — Hiểu bài toán

- Đầu vào: ảnh bất kỳ (khung hình webcam, ảnh chụp, frame video), có thể chứa 0..n khuôn mặt.
- Đầu ra: với mỗi mặt — vị trí (bounding box) + cảm xúc + độ tin cậy; và theo thời gian — xu hướng cảm xúc của người dùng.
- Tách thành **2 bài toán con** vì một model phân lớp không thể tự tìm mặt trong ảnh lớn, và dữ liệu cảm xúc (FER2013) chỉ gồm mặt đã cắt sẵn. Tách ra cho phép dùng bộ dữ liệu tốt nhất cho từng bài.

## Bước 2 — Thu thập dữ liệu

| Bộ | Vai trò | Lý do chọn |
|---|---|---|
| WIDER FACE | Học phát hiện mặt | Đa dạng tư thế, kích thước, che khuất; có sẵn bản nhãn YOLO |
| FER2013 | Học phân lớp cảm xúc | Chuẩn phổ biến 7 lớp, đủ lớn (~36k ảnh) để fine-tune CNN |

Chi tiết từng bộ: [02-du-lieu-anh.md](02-du-lieu-anh.md).

## Bước 3 — Khảo sát & làm sạch

- **FER2013:** đã chia sẵn train/test theo thư mục lớp. Khảo sát cho thấy mất cân bằng (disgust 1,5%). `ImageFolder` tự gán nhãn theo **thứ tự chữ cái** của tên thư mục → thứ tự này được ghi cứng ở `EMOTIONS` trong `ai-service/realtime_emotion.py` và `frontend/src/lib/emotions.js`. Sai thứ tự = model đoán đúng nhưng hiển thị sai tên.
- **WIDER FACE:** chỉ lấy ảnh có đuôi `.jpg/.jpeg/.png`, ghép cặp ảnh–nhãn theo tên file, trộn ngẫu nhiên (seed 42, tái lập được) rồi chia 80/10/10 (`yolo-dectection.ipynb`, cell 3).

## Bước 4 — Tiền xử lý & tăng cường dữ liệu

### Classifier (EfficientNet-B2)

| Bước | Train | Test / lúc chạy | Mục đích |
|---|---|---|---|
| Resize 260×260 | ✔ | ✔ | Kích thước gốc của EfficientNet-B2 |
| RandomHorizontalFlip | ✔ | — | Cảm xúc không phụ thuộc trái/phải |
| RandomRotation(±15°) | ✔ | — | Chịu được đầu nghiêng nhẹ |
| ColorJitter(brightness 0.2, contrast 0.2) | ✔ | — | Chịu được ánh sáng khác nhau |
| ToTensor (/255) | ✔ | ✔ | Đưa về [0,1] |
| Normalize mean/std ImageNet | ✔ | ✔ | Khớp phân phối mà trọng số pretrained đã học |

Lúc chạy, `preprocess_face()` tái hiện **đúng** nhánh test bằng OpenCV + NumPy (không cần PyTorch): BGR→xám → resize → xám→3 kênh → /255 → chuẩn hoá → HWC→NCHW. Bước chuyển xám để khớp FER2013 (ảnh xám, `ImageFolder` nhân thành 3 kênh giống nhau).

### Detector (YOLOv8n)

Ultralytics tự áp dụng: letterbox về 640×640, mosaic augmentation (tắt ở 10 epoch cuối: `close_mosaic=10`), HSV jitter, flip, scale/translate.

## Bước 5 — Trích chọn đặc trưng & học mô hình

Không trích đặc trưng thủ công (HOG, LBP…). Cả hai model là **CNN học đặc trưng tự động**:

- **YOLOv8n** — fine-tune từ `yolov8n.pt` (COCO), 1 lớp `face`, 50 epoch, AdamW lr 0.001, cosine LR. Kết quả: `best.pt`.
- **EfficientNet-B2** — trọng số ImageNet, thay head bằng `Dropout(0.5) + Linear(1408 → 7)` (sau Dropout 0.3 có sẵn), fine-tune toàn mạng (7,71 triệu tham số). Tách 10% train làm val (phân tầng, seed 42). Loss là Weighted Cross-Entropy. Adam lr 0.001 + weight decay 1e-4. ReduceLROnPlateau và EarlyStopping (patience 7) đều theo val loss, tối đa 60 epoch. Lưu checkpoint có val Macro-F1 cao nhất. Script: `ai-service/experiments/train_classifier.py` (lượt `effnet_B`). Kết quả: `efficientnet_b2_fer2013.pth`.
- **CNN tự xây (baseline)** — 4 khối [Conv3×3-BN-ReLU ×2 → MaxPool → Dropout 0.25] (64→128→256→512 kênh), FC 4608→512→7, đầu vào xám 48×48, khoảng 7,05 triệu tham số. Dùng cùng cách tách dữ liệu và cùng quy trình train để so sánh với EfficientNet-B2.

Kỹ thuật chi tiết: [04-ky-thuat-khai-thac.md](04-ky-thuat-khai-thac.md).

## Bước 6 — Đánh giá

| Model | Chỉ số |
|---|---|
| YOLOv8n | Precision, Recall, mAP@0.5, mAP@0.5:0.95 trên tập val (1.288 ảnh) |
| YOLOv8n vs Haar | AP@0.5, P/R/F1, recall theo cỡ mặt trên WIDER FACE val chính thức (3.226 ảnh) |
| EfficientNet-B2 vs CNN tự xây | Accuracy, Macro-/Weighted-F1, P/R/F1 từng lớp, ma trận nhầm lẫn trên FER2013 test (trong miền) và RAF-DB test (ngoài miền, màu/xám) |

Kết quả cụ thể và nhận xét: [05-bao-cao-thuc-nghiem.md](05-bao-cao-thuc-nghiem.md).

## Bước 7 — Đóng gói & triển khai

1. `ai-service/export_to_onnx.py` xuất cả 2 model sang **ONNX** (opset 13). EfficientNet xuất với batch động.
2. `EmotionPipeline` nạp ONNX bằng ONNX Runtime, **tự chọn provider**: CUDA → OpenVINO → CPU.
3. Backend FastAPI nạp pipeline **một lần** lúc khởi động (`services/inference.py`), cung cấp REST + WebSocket.

## Bước 8 — Khai thác khi vận hành (inference pipeline)

Với mỗi ảnh đầu vào (`EmotionPipeline.predict`):

```
ảnh BGR (H×W×3)
  └─► YOLO ONNX (letterbox 640, NMS, conf ≥ 0.4) ──► n box [x1,y1,x2,y2]
        └─► mỗi box: cắt ROI frame[y1:y2, x1:x2]
              └─► preprocess_face (260×260, chuẩn hoá)
                    └─► EfficientNet ONNX ──► 7 logits ──► softmax ──► argmax
                          └─► {box, emotion, score, probs}
```

Ba nguồn ảnh, ba chiến lược lấy mẫu:

| Nguồn | Lấy mẫu | Code |
|---|---|---|
| Webcam | Client chụp canvas → JPEG, **back-pressure**: chỉ gửi frame mới khi đã nhận kết quả frame trước (1 frame "in-flight"); server luôn xử lý **frame mới nhất** (bỏ frame cũ) → tốc độ tự khớp sức máy, không dồn trễ | `frontend/src/components/WebcamView.jsx`, `backend/app/websocket/emotion_ws.py` |
| Ảnh tĩnh | Toàn bộ ảnh, 1 lần | `backend/app/api/detect.py` |
| Video | **1 frame / giây** (seek theo `sec × fps`), giới hạn 60 s | `backend/app/services/video.py` |

## Bước 9 — Tri thức đầu ra

Dữ liệu nhãn thô được **gộp** thành thông tin có ý nghĩa:

1. **Gộp theo cửa sổ thời gian (webcam):** gom mọi khuôn mặt trong 2 giây → lấy **mode** (cảm xúc xuất hiện nhiều nhất) → confidence = trung bình score của cảm xúc đó → ghi 1 dòng `emotion_logs`. Giảm ~10–16 lần số bản ghi so với ghi từng frame và lọc nhiễu dao động giữa các frame.
2. **Timeline video:** mỗi giây chọn khuôn mặt có score cao nhất → chuỗi `(t, emotion, score)`; tóm tắt bằng đếm tần suất + cảm xúc nổi trội.
3. **Thống kê người dùng:** `GROUP BY emotion` trên log → phân bố cảm xúc (`/api/logs/stats`, biểu đồ ở `/history`).
4. **Xuất CSV:** cho phép phân tích tiếp ở Excel/pandas (xu hướng theo giờ, so sánh phiên…).
