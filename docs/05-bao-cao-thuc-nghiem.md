# 05 — Báo cáo thực nghiệm

> Nguyên tắc: báo cáo chỉ ghi **số liệu có thật** — lấy từ output còn lưu trong notebook hoặc đo trực tiếp trên máy. Chỗ nào chưa có số liệu được ghi rõ là *chưa có*.

## 1. Môi trường

| | Huấn luyện | Đo suy luận |
|---|---|---|
| Nơi chạy | Kaggle Notebook (GPU) | Máy local |
| Phần cứng | GPU Kaggle (YOLO dùng ~9–12 GB VRAM với batch 16) | Intel Core i7-14650HX, **chỉ CPU** |
| Phần mềm | PyTorch, torchvision, Ultralytics | Python 3.12, ONNX Runtime 1.23.2 (CPUExecutionProvider), Ultralytics 8.4.64 |

## 2. Mô hình phát hiện khuôn mặt — YOLOv8n trên WIDER FACE

### Cấu hình

| Tham số | Giá trị |
|---|---|
| Khởi tạo | `yolov8n.pt` (COCO) |
| Dữ liệu | 10.304 train / 1.288 val / 1.288 test |
| Epoch | 50 |
| imgsz / batch | 640 / 16 |
| Optimizer | AdamW, lr0 = 0.001, cosine LR |
| Augmentation | mặc định Ultralytics, `close_mosaic=10` |

### Kết quả trên tập val (1.288 ảnh, 18.388 khuôn mặt)

Output notebook còn lưu được các epoch đầu:

| Epoch | box_loss | cls_loss | dfl_loss | Precision | Recall | mAP@0.5 | mAP@0.5:0.95 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 1.767 | 1.011 | 1.043 | 0.764 | 0.466 | 0.462 | 0.235 |
| 5 | 1.733 | 0.968 | 1.031 | 0.815 | 0.460 | 0.450 | 0.231 |
| 6 | 1.718 | 0.948 | 1.020 | 0.776 | 0.489 | 0.468 | 0.245 |

Chỉ số của epoch cuối / `best.pt` **chưa có** trong notebook (output bị cắt). Muốn lấy số cuối: chạy `yolo val model=best.pt data=dataset_split.yaml` trên Kaggle, hoặc xem `runs/detect/train/results.csv`.

### Nhận xét
- Loss cả 3 thành phần giảm đều → model đang hội tụ, chưa có dấu hiệu overfit ở giai đoạn đầu.
- **Precision cao (~0,78) nhưng recall thấp (~0,47–0,49):** model ít báo nhầm nhưng bỏ sót nhiều mặt. Nguyên nhân là đặc thù WIDER FACE — rất nhiều mặt cực nhỏ (vài pixel), bị che, mờ trong ảnh đám đông. YOLOv8n là bản nhỏ nhất, ở imgsz 640 các mặt nhỏ chỉ còn 1–2 ô lưới.
- Với bối cảnh ứng dụng (mặt lớn, chính diện trước webcam) đây không phải vấn đề: thử trên ảnh mẫu `zidane.jpg` (1280×720) detector tìm đủ **2/2** khuôn mặt.

## 3. Mô hình phân lớp cảm xúc — EfficientNet-B2 trên FER2013

### Cấu hình

| Tham số | Giá trị |
|---|---|
| Khởi tạo | ImageNet (`IMAGENET1K_V1`) |
| Head | Dropout 0.5 + Linear(1408 → 7) |
| Dữ liệu | 28.709 train / 7.178 test |
| Đầu vào | 260 × 260, chuẩn hoá ImageNet |
| Augmentation | flip ngang, xoay ±15°, jitter sáng/tương phản 0.2 |
| Optimizer | Adam, lr 0.001, weight decay 1e-4, batch 64 |
| Lịch lr | ReduceLROnPlateau (factor 0.1, patience 3) |
| Dừng sớm | EarlyStopping patience 7 trên test loss, tối đa 100 epoch |
| Lưu model | checkpoint có test accuracy cao nhất → `efficientnet_b2_fer2013.pth` (~31 MB) |

### Kết quả
Notebook `efficientnet-b02.ipynb` **không lưu output** (đã xoá output trước khi commit) nên chưa có số accuracy/loss. Mốc tham khảo cho FER2013: con người ~65 ± 5%; các CNN fine-tune từ ImageNet thường đạt khoảng 65–73%.

Để bổ sung số liệu, chạy lại cell train (giữ output) và thêm cell đánh giá:

```python
from sklearn.metrics import classification_report, confusion_matrix
# y_true, y_pred thu từ test_loader với model.eval()
print(classification_report(y_true, y_pred, target_names=train_dataset.classes, digits=3))
print(confusion_matrix(y_true, y_pred))
```

Kiểm tra định tính trên `zidane.jpg`: 2 khuôn mặt → `neutral 0.89` và `sad 0.56–0.62` (score dao động nhẹ theo độ nén JPEG).

## 4. Hiệu năng suy luận (đo thực tế, CPU)

Đo trên ảnh 1280×720 có 2 khuôn mặt, trung bình 20 lần sau 3 lần khởi động:

| Bước | Thời gian |
|---|---:|
| YOLO detect (letterbox 640 + NMS) | 54,4 ms |
| EfficientNet-B2 / 1 khuôn mặt | 18,4 ms |
| **`predict()` trọn gói, 2 mặt** | **158,5 ms ≈ 6,3 fps** |

Kích thước tensor ONNX:
- YOLO: vào `[1, 3, 640, 640]` → ra `[1, 5, 8400]`
- EfficientNet: vào `[batch, 3, 260, 260]` → ra `[batch, 7]`

Nhận xét:
- ~6 fps trên CPU là đủ cho realtime webcam nhờ back-pressure + latest-frame-wins (không dồn trễ).
- Thời gian tăng tuyến tính theo số khuôn mặt (mỗi mặt +~18 ms) vì classifier chạy từng mặt một.
- Máy có NVIDIA GPU: cài `onnxruntime-gpu` sẽ chuyển sang CUDA tự động.

## 5. Kiểm thử hệ thống

| Bộ test | Kết quả |
|---|---|
| `pytest` (health, auth, WS hợp lệ, WS sai token 1008) | **4/4 pass** |
| `scripts/e2e_auth.py` (register/409/login/401/me/WS) | **pass toàn bộ** |
| `scripts/e2e_logs.py` (log theo mẫu ≤ 1/2 s) | **pass toàn bộ** |
| `POST /api/detect/image` (zidane.jpg) | 2 mặt, đúng định dạng |
| `POST /api/detect/video` (clip 5 s, 25 fps) | 5 mẫu (1/giây), timeline + summary đúng |

## 6. Hạn chế

1. **Lệch miền FER2013 ↔ webcam:** train trên ảnh xám 48×48, chạy trên ảnh màu độ phân giải cao.
2. **Mất cân bằng lớp:** không dùng class weight / oversampling → lớp `disgust` (1,5%) gần như không được học tốt.
3. **Chọn model theo test accuracy và early stopping theo test loss** — dùng tập test làm tập validation nên số đo trên test bị lạc quan; cần tách riêng tập val từ train.
4. **Thiếu số liệu cuối** của cả 2 model trong notebook (mục 2, 3).
5. Classifier chạy từng mặt, chưa gom batch.

## 7. Hướng cải tiến (theo thứ tự lợi ích / công sức)

1. Lúc chạy, chuyển ROI sang **ảnh xám rồi nhân 3 kênh** trước khi chuẩn hoá — khớp miền dữ liệu train, thay đổi 1 dòng trong `preprocess_face`. Cần đo lại accuracy trước khi áp dụng.
2. Thêm **lề 10–20%** quanh box YOLO khi cắt mặt (FER2013 có lấy cả trán, cằm).
3. Train lại EfficientNet với **class-weighted cross-entropy** hoặc `WeightedRandomSampler`; tách val 10% từ train; báo cáo F1 macro + ma trận nhầm lẫn.
4. Gom tất cả mặt trong 1 frame thành **1 batch** cho EfficientNet (model đã xuất với batch động).
5. Làm mượt theo thời gian ở client (trung bình trượt xác suất vài frame) để nhãn bớt nhảy.
