# 05 — Báo cáo thực nghiệm

> Nguyên tắc: báo cáo chỉ ghi **số liệu có thật** — lấy từ output còn lưu trong notebook hoặc đo trực tiếp trên máy. Chỗ nào chưa có số liệu được ghi rõ là *chưa có*.

## 1. Môi trường

| | Huấn luyện | Đo suy luận |
|---|---|---|
| Nơi chạy | Kaggle (GPU Tesla T4 cho phân lớp, CPU cho đánh giá detector) | Máy local |
| Phần cứng | GPU Kaggle (YOLO dùng ~9–12 GB VRAM với batch 16) | Intel Core i7-1255U (10 nhân / 12 luồng, 15,3 GB RAM), **chỉ CPU** |
| Phần mềm | PyTorch, torchvision, Ultralytics | Python 3.12, ONNX Runtime 1.23.2 (CPUExecutionProvider), OpenCV 4.13.0, Ultralytics 8.4.64 |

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

### Đánh giá độc lập: Haar Cascade vs YOLOv8n trên WIDER FACE val chính thức

Script [`ai-service/experiments/eval_face_detection.py`](../ai-service/experiments/eval_face_detection.py), chạy trên Kaggle (CPU). Tập val chính thức gồm 3.226 ảnh và 39.112 mặt hợp lệ; YOLO chưa từng thấy tập này vì chỉ train trên tập train. AP@0.5 tính kiểu VOC, ghép greedy với IoU ≥ 0,5 và bỏ qua mặt GT bị đánh dấu `invalid`. P/R/F1 đo ở ngưỡng chạy thật: YOLO conf 0,4; Haar `scaleFactor=1.1, minNeighbors=5, minSize=24`.

| Chỉ số | Haar Cascade | YOLOv8n |
|---|---:|---:|
| AP@0.5 | 0,136 | **0,652** |
| Precision / Recall / F1 | 0,636 / 0,149 / 0,241 | **0,915 / 0,531 / 0,672** |
| Recall mặt lớn (≥ 96 px) | 0,520 | **0,946** |
| Recall mặt vừa (32–96 px) | 0,388 | **0,863** |
| Recall mặt nhỏ (< 32 px) | 0,045 | **0,396** |
| Thời gian / ảnh (CPU Kaggle)¹ | 1.046 ms | 125 ms |

¹ Không dùng dòng này để so tốc độ. Script import Ultralytics trước khi chạy Haar, mà Ultralytics đặt OpenCV về 1 luồng khi import, nên Haar chạy 1 luồng còn YOLO (PyTorch) dùng đủ lõi. Đo lại trên i7-1255U với 12 ảnh WIDER: Haar 437 ms/ảnh khi 1 luồng, 74 ms/ảnh khi 12 luồng. Phép so tốc độ công bằng nằm ở mục 4: Haar 60 ms, YOLO 166 ms mỗi khung 1280×720. Script đã được sửa để khôi phục số luồng ở lần chạy sau.

Kết quả gốc: [`ai-service/experiments/results/face_detection/`](../ai-service/experiments/results/face_detection/).

## 3. Mô hình phân lớp cảm xúc — EfficientNet-B2 trên FER2013

Model đang chạy trong app là **`effnet_B`**, được train lại bằng [`ai-service/experiments/train_classifier.py`](../ai-service/experiments/train_classifier.py) trên Kaggle (GPU Tesla T4). Model cũ của notebook `efficientnet-b02.ipynb` được giữ để đối chiếu với tên `old_effnet`. Checkpoint của nó từng được chọn bằng tập test.

### Cấu hình (model đang dùng)

| Tham số | Giá trị |
|---|---|
| Khởi tạo | ImageNet (`IMAGENET1K_V1`), fine-tune toàn mạng: 7.710.857 tham số, tất cả đều được cập nhật |
| Head | Dropout 0.3 (có sẵn của torchvision) → Dropout 0.5 → Linear(1408 → 7) |
| Dữ liệu | FER2013: 25.838 train / 2.871 val (tách 10% từ train, phân tầng, seed 42) / 7.178 test |
| Đầu vào | Xám → 3 kênh, 260 × 260, chuẩn hoá ImageNet |
| Augmentation | Flip ngang, xoay ±15°, dịch 10%, jitter sáng/tương phản 0.2 |
| Loss | **Weighted Cross-Entropy**. Trọng số = √(N / (K·n_c)) rồi chuẩn hoá về trung bình 1, tính trên tập train sau khi tách: angry 0,81 · disgust 2,44 · fear 0,80 · happy 0,60 · neutral 0,72 · sad 0,73 · surprise 0,90 |
| Optimizer | Adam, lr 0.001, weight decay 1e-4, batch 64, mixed precision |
| Lịch lr | ReduceLROnPlateau theo **val loss** (factor 0.1, patience 3) |
| Dừng sớm | Patience 7 trên **val loss**, tối đa 60 epoch → dừng ở epoch 17 |
| Lưu model | Checkpoint có **val Macro-F1** cao nhất (epoch 17) → `efficientnet_b2_fer2013.pth` / `emotion_effnet.onnx` |

### Kết quả

Tập test FER2013 (7.178 ảnh) là **trong miền**. Tập test RAF-DB (3.068 ảnh màu, đã căn mặt, chưa từng dùng khi train) là **ngoài miền**.

| Model | Chọn checkpoint bằng | FER Acc | FER Macro-F1 | RAF màu Acc / F1 | RAF xám Acc / F1 |
|---|---|---:|---:|---:|---:|
| `old_effnet` (notebook cũ) | **tập test** ⚠ | 0,713 | 0,706 | 0,626 / 0,445 | 0,628 / 0,461 |
| `effnet_A` (CE thường) | val | 0,697 | 0,678 | 0,377 / 0,324 | 0,626 / 0,474 |
| **`effnet_B` (Weighted CE, đang dùng)** | val | 0,699 | 0,686 | 0,532 / 0,402 | **0,651 / 0,480** |
| `cnn_noaug` (CNN tự xây) | val | 0,671 | 0,655 | — | 0,585 / 0,397 |
| `cnn_aug` | val | 0,682 | 0,661 | — | 0,648 / 0,462 |
| `cnn_aug_w` | val | 0,676 | 0,647 | — | 0,656 / 0,471 |

Con số FER 0,713 của `old_effnet` **lạc quan**: checkpoint, lịch lr và dừng sớm của nó đều dựa trên tập test, và nó được train trên 100% tập train. Model trong app được thay bằng `effnet_B` vì model này được chọn bằng tập val độc lập và **khái quát tốt nhất ngoài miền**: trên RAF-DB xám, accuracy 0,651 so với 0,628 và Macro-F1 0,480 so với 0,461.

### Các phép so sánh

- **Ảnh xám vs ảnh màu lúc suy luận.** Dùng cùng checkpoint trên RAF-DB, chuyển xám giúp `effnet_B` tăng 0,532 → 0,651 accuracy và `effnet_A` tăng 0,377 → 0,626. Không lần nào ảnh màu tốt hơn. Đây là căn cứ cho bước xám trong `preprocess_face`.
- **Augmentation.** Không có augmentation, `cnn_noaug` đạt train acc 0,925 còn val acc chỉ 0,662, và val loss tăng lại từ khoảng epoch 12. Có augmentation, `cnn_aug` đạt train 0,702, val 0,689. Ngoài miền, RAF Macro-F1 tăng 0,397 → 0,462.
- **Trọng số lớp.** So `cnn_aug_w` với `cnn_aug`: recall disgust 0,58 → 0,68 nhưng precision 0,74 → 0,52, Macro-F1 trên FER giảm nhẹ 0,661 → 0,647. So `effnet_B` với `effnet_A`: Macro-F1 trên FER 0,678 → 0,686, recall disgust 0,59 → 0,68. Tóm lại, trọng số lớp giúp model bắt lớp hiếm nhiều hơn và đổi lại bằng precision.
- **CNN tự xây vs EfficientNet-B2 (cùng augmentation + Weighted CE).** Trên FER, EfficientNet-B2 tốt hơn: 0,699 / 0,686 so với 0,676 / 0,647. Trên RAF-DB xám, hai model **ngang nhau**: 0,651 / 0,480 so với 0,656 / 0,471. EfficientNet hội tụ sau khoảng 10–17 epoch, CNN cần khoảng 40–55 epoch.

Log từng epoch, đường học và ma trận nhầm lẫn của từng lượt chạy: [`ai-service/experiments/results/`](../ai-service/experiments/results/).

## 4. Thử nghiệm realtime: hai pipeline trên cùng một video (CPU)

Script [`ai-service/experiments/benchmark_realtime.py`](../ai-service/experiments/benchmark_realtime.py). Pipeline đề xuất dùng đúng `EmotionPipeline` của app. Baseline là Haar Cascade + CNN tự xây (`cnn_aug_w`, xuất ONNX).

**Video:** ghép 14 clip RAVDESS (Livingstone & Russo 2018, CC BY-NC-SA 4.0) của diễn viên 01–02, mỗi clip một biểu cảm, tổng 1.620 khung 1280×720 (~29,8 fps). Nhãn gán theo đoạn ([`video_segments.csv`](../report_assets/05_realtime/video_segments.csv)), và mặt có mặt ở mọi khung.

**Cách chạy:** i7-1255U, chỉ CPU, CPU ở chế độ `powersave`. OpenCV dùng 12 luồng, ONNX Runtime để mặc định. Hai pipeline xử lý tuần tự từng khung, batch 1, không bỏ khung. 3 khung đầu được dùng để khởi động và không tính, nên mỗi pipeline có 1.617 khung đo. Latency tính từ lúc có khung đã giải mã đến lúc phân lớp xong mọi mặt trong khung.

| Chỉ số | Haar + CNN (baseline) | YOLOv8n + EfficientNet-B2 |
|---|---:|---:|
| Latency trung bình / p50 / p95 | **125 / 115 / 184 ms** | 221 / 219 / 261 ms |
| FPS xử lý | **8,0** | 4,5 |
| Phát hiện mặt / khung | **60 ms** | 166 ms |
| Phân lớp / mặt | 65 ms | 55 ms |
| Tỉ lệ khung tìm thấy mặt | 98,9% | **100%** |
| Đổi nhãn / giây (trong đoạn cùng biểu cảm) | 5,17 | **2,64** |
| RAM đỉnh (tiến trình riêng) | **233 MB** | 603 MB |
| CPU trung bình (% của 1 luồng) | 1.090% | 1.158% |
| Accuracy / Macro-F1 theo khung | **0,547 / 0,531** | 0,449 / 0,409 |
| Đúng theo đoạn (bỏ phiếu đa số) | **8/14** | 7/14 |

Số liệu gốc nằm ở [`report_assets/05_realtime/`](../report_assets/05_realtime/). RAM được đo lại cho từng pipeline trong một tiến trình riêng (300 khung đầu). Lần chạy chung nạp cả hai pipeline vào một tiến trình nên RSS khi đó không tách được.

**Cắt ROI vuông (đã áp dụng vào app).** Box của YOLO (học từ WIDER FACE) cao khoảng 1,4 lần bề rộng. Khi resize thẳng về 260×260, khuôn mặt bị bóp méo. `square_crop` cắt một hình vuông cùng tâm, cạnh bằng cạnh dài của box. Cách cắt được **chọn trên video của diễn viên 03–04**, sau đó mới kiểm tra trên video benchmark:

| Cách cắt (EfficientNet-B2) | Diễn viên 03–04 (chọn) | Video benchmark (kiểm tra) |
|---|---:|---:|
| Box YOLO gốc (trước) | 0,558 | 0,392 |
| **Vuông, cạnh = cạnh dài (chọn)** | **0,583** | **0,448** |
| Vuông ×1,1 | 0,576 | 0,469 |
| Vuông ×1,2 | 0,566 | 0,466 |
| Thu về 48×48 rồi phóng 260 | thấp hơn với mọi cách cắt từ box YOLO (0,503–0,551) | — |

Trên benchmark, việc cắt vuông nâng accuracy theo khung 0,386 → 0,449 và số đoạn đúng 5/14 → 7/14. Kết quả trước khi đổi được giữ ở `report_assets/05_realtime/truoc_khi_cat_vuong/`. Cột ×1,1 và ×1,2 cho số cao hơn trên video benchmark, nhưng không được chọn vì thua trên tập dùng để chọn.

Nhận xét:
- Baseline **nhanh hơn**: Haar trên ảnh 1280×720 tốn khoảng 60 ms, còn YOLO tốn khoảng 166 ms. Thời gian phân lớp mỗi mặt gần bằng nhau, vì CNN kiểu VGG ở 48×48 tốn khoảng 1,1 GFLOP, xấp xỉ EfficientNet-B2 ở 260×260 (khoảng 1,0 GFLOP).
- Trên video studio chính diện, baseline đúng nhiều khung hơn (0,547 so với 0,449), nhưng **chưa khẳng định được là đúng hơn**. Với 14 đoạn của 2 diễn viên, KTC 95% của chênh lệch (bootstrap theo đoạn) là −0,29 đến +0,11, vẫn chứa 0. Video studio là điều kiện lý tưởng cho Haar, và mặt trong RAVDESS gần với kiểu mặt căn giữa của FER2013 48×48. Baseline đoán `fear` quá nhiều.
- Pipeline đề xuất cho **nhãn ổn định hơn**: số lần đổi nhãn mỗi giây chỉ bằng khoảng một nửa (KTC 95% không chứa 0). Trên video này cả hai đều gần như luôn tìm thấy mặt (100% so với 98,9%); khác biệt về phát hiện mặt chỉ lộ rõ trên ảnh đời thực (WIDER FACE, mục 2).
- ~4,5 fps vẫn dùng được cho webcam nhờ back-pressure + latest-frame-wins (không dồn trễ). Thời gian tăng tuyến tính theo số mặt vì classifier chạy từng mặt.

Kích thước tensor ONNX:
- YOLO: vào `[1, 3, 640, 640]` → ra `[1, 5, 8400]`
- EfficientNet: vào `[batch, 3, 260, 260]` → ra `[batch, 7]`

### Tổng hợp so sánh hai pipeline

Gom từ mục 2–4 vào một bảng, kèm khoảng tin cậy để tách khác biệt thật khỏi dao động mẫu. Bảng đầy đủ: [`report_assets/06_pipeline_comparison/pipeline_comparison.csv`](../report_assets/06_pipeline_comparison/pipeline_comparison.csv), hình `fig18_pipeline_comparison.png`.

| Tầng | Chỉ số | Haar + CNN | YOLOv8n + EffNet-B2 | Kết luận |
|---|---|---:|---:|---|
| Phát hiện (WIDER val) | AP@0,5 | 0,136 | **0,652** | Đề xuất tốt hơn (gấp 4,8 lần) |
| | Recall mặt nhỏ / vừa / lớn | 0,045 / 0,388 / 0,520 | **0,396 / 0,863 / 0,946** | Đề xuất tốt hơn |
| Phân lớp (FER2013 test) | Accuracy | 0,676 | **0,699** | Đề xuất tốt hơn, KTC 95% +0,014 đến +0,033 |
| | Macro-F1 | 0,647 | **0,686** | Đề xuất tốt hơn, KTC 95% +0,027 đến +0,051 |
| Phân lớp (RAF-DB xám) | Accuracy / Macro-F1 | 0,656 / 0,471 | 0,651 / 0,480 | Chưa phân biệt được |
| Realtime (RAVDESS, i7-1255U) | FPS | **8,0** | 4,5 | Baseline nhanh hơn 1,8 lần |
| | RAM đỉnh | **233 MB** | 603 MB | Baseline ít hơn 2,6 lần |
| | Đổi nhãn / giây | 5,17 | **2,64** | Đề xuất ổn định hơn, KTC 95% của mức giảm: 1,25 đến 3,91 lần/giây |
| | Accuracy theo khung | 0,547 | 0,449 | Chưa phân biệt được (KTC 95% −0,29 đến +0,11) |
| | Đoạn đúng | 8/14 | 7/14 | Chưa phân biệt được |

Cách tính KTC:
- **Phân lớp:** bootstrap ghép cặp theo ảnh, 2.000 lần.
- **Realtime:** bootstrap theo đoạn video (14 đoạn), vì các khung trong một đoạn phụ thuộc nhau. Video chỉ có 2 diễn viên nên KTC này vẫn còn lạc quan.
- Phân lớp được so trên ảnh mặt cắt sẵn (`cnn_aug_w` và `effnet_B`), tách khỏi ảnh hưởng của detector.

Kết luận:
- Hệ đề xuất hơn rõ ở phát hiện mặt ngoài đời thực, độ chính xác trong miền và độ ổn định nhãn.
- Baseline hơn rõ ở tốc độ và bộ nhớ.
- Độ đúng trên video studio và trên ảnh ngoài miền chưa đủ dữ liệu để phân định.

## 5. Kiểm thử hệ thống

| Bộ test | Kết quả |
|---|---|
| `pytest` (health, auth, WS hợp lệ, WS sai token 1008) | **4/4 pass** |
| `scripts/e2e_auth.py` (register/409/login/401/me/WS) | **pass toàn bộ** |
| `scripts/e2e_logs.py` (log theo mẫu ≤ 1/2 s) | **pass toàn bộ** |
| `POST /api/detect/image` (zidane.jpg) | 2 mặt, đúng định dạng |
| `POST /api/detect/video` (clip 5 s, 25 fps) | 5 mẫu (1/giây), timeline + summary đúng |

## 6. Hạn chế

1. **Lệch miền FER2013 ↔ webcam:** train trên ảnh xám 48×48 đã căn mặt, chạy trên mặt do YOLO cắt ở độ phân giải cao. Màu đã được khớp (vùng mặt chuyển xám lúc chạy); vẫn còn lệch độ phân giải, cách cắt khung, góc nghiêng, ánh sáng.
2. **Lớp `disgust` ngoài miền:** dù đã dùng Weighted CE, recall disgust trên RAF-DB vẫn chỉ 0,03–0,06 với mọi model. Trên FER2013 test là 0,58–0,70. Lý do là `disgust` chỉ có 392 ảnh train, và biểu cảm này trong ảnh đời thực khác xa FER2013.
3. **Chênh lệch trong miền / ngoài miền:** accuracy giảm từ khoảng 0,70 trên FER xuống 0,65 trên RAF-DB, và Macro-F1 giảm từ 0,69 xuống 0,48. Tất cả model đều đoán `sad` quá nhiều trên RAF-DB.
4. Model cũ (`old_effnet`) đã chọn checkpoint bằng tập test. Đã khắc phục ở model mới, nhưng số 0,713 của model cũ không nên dùng để so sánh.
5. Classifier chạy từng mặt, chưa gom batch.
6. **Box trùng trên cùng một mặt:** YOLO dùng NMS IoU 0,7 (mặc định của Ultralytics). Đôi khi hai box của cùng một mặt có IoU 0,59–0,69 nên không bị gộp: gặp ở 3/12 ảnh WIDER kiểm tra tay, xem `report_assets/05_realtime/ui_04_multi_face_duplicate_box.png`. Hạ NMS IoU xuống 0,5 sẽ gộp được, nhưng cần đo lại AP trên WIDER val trước khi đổi.
7. **Realtime chậm hơn baseline** (4,5 so với 8,0 fps trên i7-1255U). Trên video studio chính diện, độ đúng thấp hơn baseline trên mẫu đo, nhưng khác biệt chưa có ý nghĩa thống kê (mục 4). Dữ liệu video có nhãn mới chỉ có RAVDESS (diễn xuất, nền trắng), chưa đại diện cho webcam thật.

## 7. Hướng cải tiến (theo thứ tự lợi ích / công sức)

1. Lúc chạy, chuyển ROI sang **ảnh xám rồi nhân 3 kênh** trước khi chuẩn hoá. **Đã áp dụng và đã đo:** trên RAF-DB, accuracy tăng 0,532 → 0,651 (mục 3).
2. Cắt mặt theo **hình vuông cùng tâm** thay vì box YOLO gốc. **Đã áp dụng và đã đo** (mục 4). Lề thêm ×1,1–1,2 đã thử nhưng không tốt hơn trên tập dùng để chọn.
3. Train lại EfficientNet với **class-weighted cross-entropy**, tách val 10% từ train, báo cáo Macro-F1 + ma trận nhầm lẫn. **Đã làm** (`effnet_B`, mục 3).
4. Gom tất cả mặt trong 1 frame thành **1 batch** cho EfficientNet (model đã xuất với batch động).
5. Làm mượt theo thời gian ở client (trung bình trượt xác suất vài frame) để nhãn bớt nhảy.
6. Hạ **NMS IoU của YOLO về 0,5** để bỏ box trùng (hạn chế 6), sau đó đo lại AP trên WIDER val.
