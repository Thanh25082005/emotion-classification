# 07 — Khai thác dữ liệu ảnh khi huấn luyện mô hình

Tài liệu này đi qua **từng cell** của 2 notebook trong `ai-service/notebooks/`, giải thích dữ liệu ảnh được đọc, biến đổi, chia tập, đưa vào mô hình và đánh giá ra sao. Cuối mỗi phần là các **vấn đề phát hiện được** khi đọc mã và **cách sửa**.

| Notebook | Mô hình | Dữ liệu | Đầu ra |
|---|---|---|---|
| `yolo-dectection.ipynb` | YOLOv8n — phát hiện khuôn mặt | WIDER FACE (bản YOLO) | `best.pt` |
| `efficientnet-b02.ipynb` | EfficientNet-B2 — phân lớp 7 cảm xúc | FER2013 | `efficientnet_b2_fer2013.pth` |

Cả hai chạy trên **Kaggle Notebook có GPU**, dữ liệu gắn qua `/kaggle/input/...`, kết quả ghi ra `/kaggle/working`.

---

## Phần 1 — Notebook YOLO: khai thác WIDER FACE

### Luồng dữ liệu tổng quát

```
/kaggle/input/.../images/*.jpg  ┐
/kaggle/input/.../labels/*.txt  ┘──► lọc đuôi ảnh ──► shuffle(seed=42) ──► chia 80/10/10
                                                                   │
                                     symlink sang /kaggle/working/wider_face_split/{images,labels}/{train,val,test}
                                                                   │
                                           dataset_split.yaml (path, train, val, test, names)
                                                                   │
                                  YOLO('yolov8n.pt').train(...)  ──► runs/detect/train/weights/best.pt
```

### Cell 1 — Cài thư viện
```python
!pip install ultralytics -q
```
Cảnh báo xung đột phụ thuộc (`dask-cuda`, `cudf`, `numba`…) trong output là của các gói có sẵn trên Kaggle, **không ảnh hưởng** tới Ultralytics.

### Cell 2 — Kiểm tra môi trường
```python
model = YOLO('yolov8n.pt')
print(model.device)    # in ra 'cpu' — bình thường
```
`model.device` báo `cpu` vì model chưa được chuyển sang GPU lúc khởi tạo; khi `train(device=0)` Ultralytics mới đưa lên CUDA. Không phải lỗi.

### Cell 3 — Thu thập, làm sạch, chia tập

Các bước khai thác dữ liệu trong cell này:

1. **Liệt kê & lọc:** chỉ giữ file có đuôi `.jpg/.jpeg/.png` (loại file rác, file ẩn).
2. **Trộn có seed:** `random.seed(42); random.shuffle(all_images)` → mỗi lần chạy chia giống nhau, kết quả **tái lập được**.
3. **Chia theo tỉ lệ:** `train_end = int(N*0.8)`, `val_end = train_end + int(N*0.1)`, phần còn lại là test.
4. **Ghép cặp ảnh–nhãn theo tên:** `abc.jpg` ↔ `abc.txt`.
5. **Symlink thay vì copy:** `os.symlink(src, dst)` — không nhân đôi ~2 GB ảnh, tránh đầy ổ `/kaggle/working` (giới hạn ~20 GB).

Kết quả thực tế (output notebook):

| Tập | Số ảnh |
|---|---:|
| Train | 10.304 |
| Val | 1.288 |
| Test | 1.288 |
| **Tổng** | **12.880** |

**Định dạng nhãn YOLO** (mỗi dòng 1 mặt, toạ độ chuẩn hoá theo kích thước ảnh):
```
class x_center y_center width height
0     0.4871   0.3120   0.0352 0.0581
```

### Cell 4 — Khai báo dataset
```yaml
path: /kaggle/working/wider_face_split
train: images/train
val: images/val
test: images/test
names: {0: face}
```
Ultralytics tự suy ra thư mục nhãn bằng cách thay `images` → `labels` trong đường dẫn — vì vậy cấu trúc thư mục phải song song đúng như cell 3 tạo ra.

### Cell 5 — Huấn luyện

| Tham số | Giá trị | Ý nghĩa với dữ liệu |
|---|---|---|
| `epochs` | 50 | Số lần duyệt hết 10.304 ảnh train |
| `imgsz` | 640 | Ảnh letterbox về 640×640; mặt nhỏ trong WIDER bị thu nhỏ thêm |
| `batch` | 16 | 644 bước/epoch (10.304 / 16) |
| `workers` | 2 | Luồng CPU đọc + augment ảnh |
| `optimizer` | AdamW, `lr0=0.001`, `cos_lr=True` | LR giảm dần theo cosine |
| `close_mosaic` | 10 | Tắt mosaic ở 10 epoch cuối để model quen ảnh "thật" |
| `conf`, `iou` | 0.25, 0.45 | Ngưỡng dùng khi đánh giá trên val trong lúc train |
| `cache` | False | Không nạp ảnh vào RAM (Kaggle chỉ ~30 GB RAM) |

**Augmentation tự động của Ultralytics** trong mỗi batch: mosaic 4 ảnh, HSV (hue/saturation/value), lật ngang, scale, translate. Không cần tự viết.

Log còn lưu (val: 1.288 ảnh, **18.388 khuôn mặt**):

| Epoch | GPU mem | box_loss | cls_loss | dfl_loss | P | R | mAP50 | mAP50-95 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 9.73G | 1.767 | 1.011 | 1.043 | 0.764 | 0.466 | 0.462 | 0.235 |
| 5 | 9.27G | 1.733 | 0.968 | 1.031 | 0.815 | 0.460 | 0.450 | 0.231 |
| 6 | 11.0G | 1.718 | 0.948 | 1.020 | 0.776 | 0.489 | 0.468 | 0.245 |

Trung bình **14,3 mặt/ảnh** → dữ liệu rất dày, nhiều mặt nhỏ → recall thấp là đặc trưng của WIDER FACE chứ không phải lỗi pipeline.

### Vấn đề & cách sửa (YOLO)

| # | Vấn đề | Ảnh hưởng | Cách sửa |
|---|---|---|---|
| 1 | Ảnh không có file nhãn vẫn được đưa vào tập | Ultralytics coi là ảnh "background" (không mặt) — có thể đúng hoặc là dữ liệu thiếu nhãn | Đếm số ảnh thiếu nhãn trước khi chia; nếu nhiều thì loại |
| 2 | Không có bước EDA (kích thước mặt, số mặt/ảnh) | Không biết nên dùng `imgsz` bao nhiêu | Thêm cell thống kê `width*height` của box (xem mã bên dưới) |
| 3 | Chỉ dùng tập train gốc của WIDER (12.880), bỏ tập val gốc (3.226) | Mất ~20% dữ liệu có nhãn | Gộp thêm tập val gốc nếu có bản YOLO |
| 4 | Output cuối bị cắt | Không có số liệu `best.pt` | Lưu `runs/detect/train/results.csv` + chạy `model.val(split='test')` |

Mã EDA gợi ý:

```python
import glob, numpy as np
rows = [list(map(float, l.split())) for f in glob.glob(f'{src_lbl_dir}/*.txt') for l in open(f) if l.strip()]
wh = np.array([[r[3], r[4]] for r in rows])
area_px = wh[:, 0] * wh[:, 1] * 640 * 640          # diện tích mặt khi ở imgsz=640
print('số mặt:', len(wh))
print('mặt < 16x16 px:', (area_px < 256).mean())
print('mặt < 32x32 px:', (area_px < 1024).mean())

counts = [sum(1 for _ in open(f)) for f in glob.glob(f'{src_lbl_dir}/*.txt')]
print('mặt/ảnh: mean %.1f, median %d, max %d' % (np.mean(counts), np.median(counts), max(counts)))
```

Đánh giá trên **tập test** (chưa từng dùng để chọn model):

```python
best = YOLO('/kaggle/working/runs/detect/train/weights/best.pt')
m = best.val(data='/kaggle/working/dataset_split.yaml', split='test', imgsz=640)
print(m.box.mp, m.box.mr, m.box.map50, m.box.map)   # P, R, mAP50, mAP50-95
```

---

## Phần 2 — Notebook EfficientNet-B2: khai thác FER2013

### Luồng dữ liệu tổng quát

```
/kaggle/input/.../fer2013/train/<lớp>/*.png ──► ImageFolder ──► transform 'train' (augment) ──► DataLoader(shuffle, bs=64)
/kaggle/input/.../fer2013/test/<lớp>/*.png  ──► ImageFolder ──► transform 'test'            ──► DataLoader(bs=64)
                                                       │
                                     EfficientNet-B2 (ImageNet) + head Dropout/Linear(7)
                                                       │
                   train loop ─► test loop ─► ReduceLROnPlateau ─► lưu best acc ─► EarlyStopping
                                                       │
                                        /kaggle/working/efficientnet_b2_fer2013.pth
```

### Cell 1 — Cấu hình

| Hằng số | Giá trị |
|---|---|
| `BATCH_SIZE` | 64 → 449 bước/epoch (28.709 / 64) |
| `EPOCHS` | 100 (thực tế dừng sớm hơn nhờ early stopping) |
| `LEARNING_RATE` | 0.001 |
| `NUM_CLASSES` | 7 |
| `DATA_DIR` | `/kaggle/input/datasets/msambare/fer2013` |

### Cell 2 — EarlyStopping tự viết
Theo dõi **test loss**: nếu `val_loss > best_loss − min_delta` trong 7 epoch liên tiếp → dừng. Giúp không train thừa khi model đã bão hoà (FER2013 thường overfit sau ~15–30 epoch).

### Cell 3 — Biến đổi ảnh & nạp dữ liệu

```python
'train': Resize((260,260)) → RandomHorizontalFlip → RandomRotation(15)
         → ColorJitter(brightness=0.2, contrast=0.2) → ToTensor → Normalize(ImageNet)
'test' : Resize((260,260)) → ToTensor → Normalize(ImageNet)
```

Những gì xảy ra với **một ảnh FER2013** khi đi qua pipeline:

| Bước | Hình dạng | Ghi chú |
|---|---|---|
| Đọc PNG bằng PIL (ImageFolder) | 48×48, chế độ `L` → convert `RGB` | Ảnh xám nhân thành **3 kênh giống nhau** |
| Resize | 260×260×3 | Phóng to ~5,4 lần (nội suy bilinear) |
| Flip / Rotate / Jitter | 260×260×3 | Chỉ ở train, mỗi epoch khác nhau → "dữ liệu mới" vô hạn |
| ToTensor | 3×260×260, [0,1] | |
| Normalize | 3×260×260, ~N(0,1) | Theo mean/std ImageNet |
| DataLoader | 64×3×260×260 | `num_workers=2`, `pin_memory=True` |

`ImageFolder` gán nhãn theo **thứ tự chữ cái** tên thư mục:
`0 angry · 1 disgust · 2 fear · 3 happy · 4 neutral · 5 sad · 6 surprise` — đây chính là `EMOTIONS` trong `ai-service/realtime_emotion.py`.

### Cell 4 — Mô hình
```python
model = models.efficientnet_b2(weights=EfficientNet_B2_Weights.IMAGENET1K_V1)
model.classifier[1] = nn.Sequential(nn.Dropout(0.5, inplace=True), nn.Linear(1408, 7))
```
Transfer learning: backbone đã học đặc trưng thị giác chung trên 1,28 triệu ảnh ImageNet; chỉ thay lớp cuối 1000 lớp → 7 lớp. **Không đóng băng** lớp nào — toàn bộ mạng được fine-tune.

### Cell 5 — Hàm mất mát, optimizer, lịch LR
- `CrossEntropyLoss()` — **không có trọng số lớp**.
- `Adam(lr=1e-3, weight_decay=1e-4)`.
- `ReduceLROnPlateau(mode='min', factor=0.1, patience=3)` theo test loss: 1e-3 → 1e-4 → 1e-5.
- `EarlyStopping(patience=7)`.

### Cell 6 — Vòng lặp huấn luyện
Mỗi epoch:
1. `model.train()` → duyệt `train_loader`: forward → loss → backward → `optimizer.step()`; cộng dồn loss và số dự đoán đúng.
2. `model.eval()` + `torch.no_grad()` → duyệt `test_loader`: tính test loss/accuracy.
3. `scheduler.step(val_loss)` — giảm LR nếu cần.
4. Nếu `val_acc > best_acc` → `torch.save(model.state_dict(), ...)`.
5. `early_stopping(val_loss)` → dừng nếu hết kiên nhẫn.

### Cell 7 — Kiểm tra file đầu ra
In đường dẫn + dung lượng (~31 MB) của `efficientnet_b2_fer2013.pth`.

### Vấn đề & cách sửa (EfficientNet)

> Notebook `efficientnet-b02.ipynb` là lần train đầu. Model đang chạy trong app đã được **train lại** bằng [`ai-service/experiments/train_classifier.py`](../ai-service/experiments/train_classifier.py) (lượt `effnet_B`), xử lý các vấn đề 1–6 bên dưới. Số liệu ở [05-bao-cao-thuc-nghiem.md](05-bao-cao-thuc-nghiem.md) mục 3.

| # | Vấn đề | Ảnh hưởng | Cách sửa |
|---|---|---|---|
| 1 | **Tập test dùng làm validation** (chọn checkpoint, giảm LR, early stopping) | Accuracy báo cáo bị **lạc quan** — model đã được "chọn" theo test | Tách 10% train làm val (stratified); chỉ chạm test 1 lần cuối — **đã sửa** |
| 2 | **Không xử lý mất cân bằng** (disgust 1,5%, happy 25%) | Gần như không bao giờ dự đoán `disgust` | `CrossEntropyLoss(weight=...)` hoặc `WeightedRandomSampler` — **đã sửa** (Weighted CE, trọng số √ nghịch đảo tần suất) |
| 3 | Chỉ đo accuracy | Che giấu lớp yếu | In `classification_report` + `confusion_matrix`, dùng **F1 macro** — **đã sửa** |
| 4 | Không lưu output/biểu đồ học | Không có số liệu để báo cáo | Lưu `history` (loss/acc mỗi epoch) ra CSV + vẽ đường học — **đã sửa** |
| 5 | Train trên ảnh xám nhưng chạy thật trên ảnh màu | Lệch miền | Thêm `transforms.Grayscale(3)` vào cả train/test **và** chuyển ROI sang xám lúc chạy; hoặc thêm `RandomGrayscale` + dữ liệu màu — **đã sửa** (đo trên RAF-DB: acc 0,532 → 0,651) |
| 6 | Không ghi seed cho PyTorch | Kết quả không tái lập | `torch.manual_seed(42)`, `np.random.seed(42)` — **đã sửa** |
| 7 | Resize 48 → 260 tốn GPU gấp ~29 lần diện tích | Train chậm | Chấp nhận (cần cho B2), hoặc thử B0 ở 224 |

Mã sửa gợi ý cho các vấn đề 1–4:

```python
import numpy as np, torch
from collections import Counter
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix
from torch.utils.data import Subset

torch.manual_seed(42); np.random.seed(42)

# (1) tách val 10% có phân tầng theo lớp
full = datasets.ImageFolder(TRAIN_DIR)
idx_tr, idx_val = train_test_split(range(len(full)), test_size=0.1,
                                   stratify=full.targets, random_state=42)
train_ds = Subset(datasets.ImageFolder(TRAIN_DIR, transform=data_transforms['train']), idx_tr)
val_ds   = Subset(datasets.ImageFolder(TRAIN_DIR, transform=data_transforms['test']),  idx_val)

# (2) trọng số lớp tỉ lệ nghịch tần suất
cnt = Counter(full.targets[i] for i in idx_tr)
w = torch.tensor([len(idx_tr) / (7 * cnt[c]) for c in range(7)], dtype=torch.float, device=device)
criterion = nn.CrossEntropyLoss(weight=w)

# (3) đánh giá cuối trên test — CHỈ 1 LẦN
model.load_state_dict(torch.load(MODEL_SAVE_PATH)); model.eval()
y_true, y_pred = [], []
with torch.no_grad():
    for x, y in test_loader:
        y_pred += model(x.to(device)).argmax(1).cpu().tolist(); y_true += y.tolist()
print(classification_report(y_true, y_pred, target_names=test_dataset.classes, digits=3))
print(confusion_matrix(y_true, y_pred))
```

---

## Phần 3 — Từ notebook tới ứng dụng

```
Kaggle: best.pt + efficientnet_b2_fer2013.pth
   │  tải về ai-service/models/
   ▼
python ai-service/export_to_onnx.py --yolo ... --effnet ...
   │  (dựng lại ĐÚNG kiến trúc head Dropout+Linear(1408,7) rồi load_state_dict)
   ▼
face_yolo.onnx + emotion_effnet.onnx (+ .onnx.data)
   │
   ▼
EmotionPipeline.predict()  — tiền xử lý PHẢI giống transform 'test' ở cell 3
```

Bảng đối chiếu **train ↔ lúc chạy** (lệch ở đâu là model sai ở đó):

| Thuộc tính | Notebook (transform 'test') | `preprocess_face()` | Khớp? |
|---|---|---|---|
| Kích thước | `Resize((260,260))` | `cv2.resize(…, (260,260))` | ✔ |
| Thứ tự kênh | RGB (PIL) | `GRAY2RGB` | ✔ |
| Thang giá trị | `ToTensor` → [0,1] | `/255.0` | ✔ |
| Chuẩn hoá | mean/std ImageNet | cùng mean/std | ✔ |
| Bố cục | CHW + batch | `transpose(2,0,1)[None]` | ✔ |
| Thứ tự nhãn | `ImageFolder.classes` | `EMOTIONS` | ✔ |
| Màu sắc | **xám** nhân 3 kênh | `BGR2GRAY` → nhân 3 kênh | ✔ (đã sửa vấn đề #5 phía suy luận) |

## Checklist khi train lại

- [x] Đặt seed (Python, NumPy, PyTorch).
- [ ] EDA: phân bố lớp (FER), kích thước & số mặt/ảnh (WIDER).
- [x] Chia train/val/test riêng biệt; test chỉ dùng 1 lần.
- [x] Xử lý mất cân bằng lớp.
- [x] Lưu lịch sử loss/metric mỗi epoch + biểu đồ.
- [x] Báo cáo P/R/mAP (YOLO) và accuracy + F1 macro + ma trận nhầm lẫn (EffNet).
- [x] In `train_dataset.classes` và đối chiếu với `EMOTIONS`.
- [ ] Export ONNX → chạy `ai-service/test_image.py` để xác nhận.
