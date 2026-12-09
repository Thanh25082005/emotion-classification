# 04 — Kỹ thuật khai thác dữ liệu ảnh

Tài liệu liệt kê **toàn bộ kỹ thuật** được dùng, theo thứ tự của pipeline, kèm vị trí trong code.

---

## A. Kỹ thuật tiền xử lý ảnh

### A1. Thay đổi kích thước (resize) và letterbox
- **Classifier:** `cv2.resize(face, (260, 260))` — kéo giãn trực tiếp, không giữ tỉ lệ (giống `transforms.Resize((260,260))` lúc train). `ai-service/realtime_emotion.py::preprocess_face`.
- **Detector:** Ultralytics dùng *letterbox* — thu nhỏ giữ tỉ lệ rồi đệm viền về 640×640, sau đó ánh xạ box ngược lại toạ độ ảnh gốc. Nhờ vậy box trả về luôn theo pixel của ảnh gốc.

### A2. Chuyển không gian màu
FER2013 là ảnh xám; `ImageFolder` đọc thành RGB với **3 kênh giống nhau**, nên model chưa từng thấy ảnh màu. Lúc chạy, vùng mặt được chuyển `BGR2GRAY` rồi `GRAY2RGB` (nhân lại 3 kênh) để khớp đúng phân phối lúc train. Đầu vào model vẫn là 3 kênh nên không phải train hay xuất lại ONNX.

### A3. Chuẩn hoá (normalization)
`x = (x/255 − mean) / std` với `mean = [0.485, 0.456, 0.406]`, `std = [0.229, 0.224, 0.225]` (thống kê ImageNet). Bắt buộc vì trọng số pretrained kỳ vọng phân phối đầu vào này.

### A4. Đổi bố cục tensor
HWC (OpenCV) → **NCHW** (PyTorch/ONNX): `np.transpose(img, (2,0,1))[None, ...]`.

### A5. Mã hoá/giải mã ảnh khi truyền
- Trình duyệt vẽ frame video lên `<canvas>` rồi `canvas.toBlob('image/jpeg', quality)` → nén JPEG giảm băng thông WebSocket.
- Server: `cv2.imdecode(np.frombuffer(bytes, uint8), IMREAD_COLOR)`. Ảnh hỏng → `None` → bỏ qua (WS) hoặc trả `400` (REST).

### A6. Cắt vùng quan tâm (ROI cropping)
`face = frame[max(0,y1):y2, max(0,x1):x2]` — kẹp toạ độ âm về 0, bỏ ROI rỗng. Đây là bước nối 2 model: đầu ra của detector là đầu vào của classifier.

---

## B. Kỹ thuật tăng cường dữ liệu (data augmentation)

| Kỹ thuật | Áp dụng | Tác dụng chống overfit |
|---|---|---|
| Horizontal flip | Classifier, Detector | Nhân đôi đa dạng tư thế |
| Rotation ±15° | Classifier | Bất biến với nghiêng đầu nhẹ |
| Color jitter (độ sáng, tương phản ±20%) | Classifier | Bất biến với điều kiện ánh sáng |
| Mosaic (ghép 4 ảnh) | Detector | Nhiều ngữ cảnh/tỉ lệ trong 1 ảnh; tắt 10 epoch cuối để model quen ảnh thật |
| HSV jitter, scale, translate | Detector | Mặc định của Ultralytics |

Augmentation chỉ áp dụng ở **train**; test và lúc chạy chỉ resize + chuẩn hoá.

---

## C. Kỹ thuật phát hiện khuôn mặt — YOLOv8n

### C1. Kiến trúc
- **Backbone CSPDarknet** (khối C2f) trích đặc trưng nhiều tầng.
- **Neck PAN-FPN** trộn đặc trưng đa tỉ lệ → phát hiện được cả mặt lớn lẫn nhỏ.
- **Head anchor-free, decoupled:** tách nhánh hồi quy box và nhánh phân lớp; dự đoán trực tiếp tâm + kích thước, không cần anchor box.
- Bản **n (nano)** ~3 triệu tham số — nhanh nhất họ YOLOv8, phù hợp CPU realtime.
- Đầu ra ONNX: `[1, 5, 8400]` = 8.400 vị trí dự đoán (từ 3 tỉ lệ lưới 80², 40², 20²) × (4 toạ độ + 1 điểm `face`).

### C2. Hàm mất mát khi train
- `box_loss` — CIoU loss: phạt sai lệch chồng lấn, khoảng cách tâm và tỉ lệ khung.
- `cls_loss` — BCE cho lớp `face`.
- `dfl_loss` — Distribution Focal Loss: học phân phối vị trí cạnh box → box chính xác hơn.

### C3. Transfer learning
Khởi tạo từ `yolov8n.pt` (học trên COCO 80 lớp) rồi fine-tune 1 lớp `face` → hội tụ nhanh hơn nhiều so với train từ đầu.

### C4. Siêu tham số
`epochs=50, imgsz=640, batch=16, optimizer=AdamW, lr0=0.001, cos_lr=True, close_mosaic=10, conf=0.25, iou=0.45`.

### C5. Hậu xử lý — ngưỡng tin cậy và NMS
1. Lọc dự đoán có điểm < `CONF` (mặc định **0.4**, cấu hình qua `.env`).
2. **Non-Maximum Suppression:** sắp theo điểm, giữ box cao nhất, loại các box có IoU > ngưỡng với nó. Loại bỏ nhiều box chồng lên cùng 1 khuôn mặt.

`IoU(A,B) = |A ∩ B| / |A ∪ B|`

### C6. Chỉ số đánh giá
- **Precision** = TP / (TP + FP) — tỉ lệ box đúng trong số box dự đoán.
- **Recall** = TP / (TP + FN) — tỉ lệ mặt thật được tìm thấy.
- **mAP@0.5** — diện tích dưới đường Precision–Recall, box đúng khi IoU ≥ 0.5.
- **mAP@0.5:0.95** — trung bình mAP ở 10 ngưỡng IoU 0.5→0.95 (bước 0.05); khắt khe về độ khít của box.

---

## D. Kỹ thuật phân lớp cảm xúc — EfficientNet-B2

### D1. Kiến trúc
- **Compound scaling:** EfficientNet mở rộng đồng thời độ sâu, độ rộng và độ phân giải theo một hệ số φ. B2 có đầu vào chuẩn **260×260**. Sau khi thay head 7 lớp, mô hình có **7.710.857 tham số** (đếm bằng `sum(p.numel())`), toàn bộ đều được cập nhật khi fine-tune.
- Khối **MBConv** (inverted residual + depthwise separable convolution) — ít phép tính hơn conv thường nhiều lần.
- **Squeeze-and-Excitation:** học trọng số cho từng kênh đặc trưng (chú ý tới kênh quan trọng).
- Kích hoạt **SiLU/Swish**.
- Đặc trưng cuối: Global Average Pooling → vector **1408 chiều**.

### D2. Transfer learning & thay head
```python
model = efficientnet_b2(weights=IMAGENET1K_V1)
model.classifier[1] = nn.Sequential(nn.Dropout(0.5), nn.Linear(1408, 7))
# classifier đầy đủ: Dropout(0.3) [sẵn có] → Dropout(0.5) → Linear(1408, 7)
```
Trọng số ImageNet đã biết cạnh, kết cấu, hình dạng → chỉ cần học thêm đặc trưng biểu cảm. Fine-tune **toàn bộ** mạng (không đóng băng backbone).

### D3. Regularization
- **Hai lớp Dropout** trước lớp Linear: 0.3 (có sẵn trong `classifier[0]` của torchvision) và 0.5 (thêm vào).
- **Weight decay 1e-4** (L2) trong Adam.
- **Data augmentation** (mục B).
- **Early stopping** (patience 7 trên **val loss**; val = 10% train tách phân tầng).

### D4. Tối ưu hoá
- Hàm mất mát **Weighted Cross-Entropy**: `L = −w_y · log softmax(z)_y`, với `w_c = √(N / (K·n_c))` chuẩn hoá về trung bình 1. Với `w_c = 1` thì đây là Cross-Entropy thường (dùng ở `effnet_A`, `cnn_aug`, `cnn_noaug`).
- **Adam**, lr 0.001, batch 64, mixed precision (AMP) trên GPU.
- **ReduceLROnPlateau** (mode `min`, factor 0.1, patience 3): nếu val loss không giảm trong 3 epoch thì lr ÷ 10.
- **Checkpoint tốt nhất:** chỉ lưu `state_dict` khi **val Macro-F1** vượt mức cao nhất trước đó. Tập test chỉ dùng một lần ở cuối. Notebook cũ chọn theo test accuracy; model đó được giữ lại dưới tên `old_effnet` để đối chiếu.

### D5. Suy luận & độ tin cậy
`softmax(z)_i = e^{z_i − max z} / Σ e^{z_j − max z}` (trừ max để ổn định số học) → `argmax` là nhãn, xác suất của nhãn đó là `score`.

---

## E. Kỹ thuật triển khai mô hình

### E1. Xuất ONNX
`ai-service/export_to_onnx.py`:
- YOLO: `model.export(format="onnx", opset=13, simplify=True, imgsz=640)`.
- EfficientNet: dựng lại **đúng** kiến trúc lúc train → `load_state_dict` → `torch.onnx.export(..., dynamic_axes={"input": {0: "batch"}})`.
- Trọng số EfficientNet lưu dạng *external data* (`.onnx` + `.onnx.data`).

### E2. Chọn execution provider tự động
`pick_providers()`: ưu tiên `CUDAExecutionProvider` → `OpenVINOExecutionProvider` → `CPUExecutionProvider`. Cùng 1 file ONNX chạy trên mọi máy trong nhóm.

### E3. Singleton model
Model nạp **một lần** trong `lifespan` của FastAPI (`services/inference.py`). Nạp mỗi request tốn hàng trăm ms và RAM.

### E4. Không chặn event loop
`predict()` nặng CPU → `run_in_threadpool` để server vẫn nhận kết nối khác trong lúc suy luận.

---

## F. Kỹ thuật xử lý luồng ảnh (stream) & video

### F1. Back-pressure phía client
Chỉ 1 frame "đang bay": gửi frame mới khi đã nhận kết quả frame trước; có watchdog mở khoá nếu chờ quá lâu. (`WebcamView.jsx::trySend`)

### F2. Producer/consumer "latest-frame-wins" phía server
Một task nhận frame liên tục và **ghi đè** vào ô "mới nhất"; vòng xử lý luôn lấy frame mới nhất → bỏ frame cũ, độ trễ không cộng dồn. (`emotion_ws.py`)

### F3. Lấy mẫu video theo thời gian
Thay vì xử lý mọi frame (25–30 fps), seek tới frame `sec × fps` cho mỗi giây → giảm ~25–30 lần khối lượng tính. Video không đọc được fps → mặc định 25. Giới hạn 60 s / 50 MB. (`services/video.py`)

### F4. Chọn khuôn mặt đại diện
Mỗi mẫu video có thể nhiều mặt → chọn mặt có `score` cao nhất làm đại diện của giây đó.

---

## G. Kỹ thuật tổng hợp & khai thác tri thức từ kết quả

### G1. Gộp theo cửa sổ thời gian (temporal windowing)
Webcam: gom kết quả trong **2 giây** → **mode** (cảm xúc nhiều nhất) + **trung bình confidence** của cảm xúc đó → 1 bản ghi. Vừa giảm dữ liệu, vừa làm mượt nhiễu frame-to-frame.

### G2. Thống kê tần suất
`SELECT emotion, COUNT(*) FROM emotion_logs WHERE user_id=? GROUP BY emotion` → phân bố cảm xúc của người dùng.

### G3. Tóm tắt chuỗi thời gian video
`Counter` trên timeline → đếm tần suất từng cảm xúc + `dominant` = cảm xúc chiếm ưu thế.

### G4. Trực quan hoá
- Overlay box + nhãn + % lên canvas (màu theo cảm xúc, `frontend/src/lib/emotions.js`).
- Thanh xác suất (`EmotionBars`), timeline (`EmotionTimeline`, Recharts), biểu đồ phân bố ở `/history`.

### G5. Xuất dữ liệu
CSV `ts, emotion, confidence` để phân tích ngoài hệ thống (pandas, Excel).

---

## H. Bảo mật & quyền riêng tư dữ liệu ảnh

- Không lưu ảnh/video người dùng; video chỉ ghi file tạm rồi `os.unlink` trong `finally`.
- Mỗi API dữ liệu yêu cầu JWT; log chỉ trả về của chính user.
- Mật khẩu băm **bcrypt**; secret JWT đọc từ biến môi trường.
