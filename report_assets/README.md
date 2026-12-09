# report_assets: số liệu, hình và nhật ký bàn giao cho báo cáo

Thư mục này gom mọi thứ bên viết báo cáo cần cho chương 2–3, theo file *Yêu cầu bàn giao cho báo cáo nhận diện biểu cảm khuôn mặt*. Hai hệ thống được đối chiếu là **Haar Cascade + CNN tự xây** (baseline) và **YOLOv8n + EfficientNet-B2** (hệ thống đề xuất, đang chạy trong ứng dụng).

- Bảng ở dạng CSV, log ở dạng CSV/JSON.
- Biểu đồ có cả PNG (220 dpi) và SVG. Hình chứa ảnh chụp chỉ có PNG.
- Ảnh giao diện giữ kích thước gốc 1440×900.
- Số thập phân trong hình dùng dấu phẩy. Trong CSV dùng dấu chấm để máy đọc được.

## 0. Trạng thái thí nghiệm

| Thí nghiệm | Trạng thái | Chạy ở đâu | File chính |
|---|---|---|---|
| Haar vs YOLOv8n trên WIDER FACE val | **Đã hoàn thành** | Kaggle CPU | `04_results/detection_*` |
| `cnn_noaug`, `cnn_aug`, `cnn_aug_w`, `effnet_A`, `effnet_B` | **Đã hoàn thành** | Kaggle GPU Tesla T4 (đã kiểm tra `device: cuda` trong log) | `02_models/`, `03_data_training/` |
| Đánh giá lại mọi checkpoint, dự đoán từng ảnh | **Đã hoàn thành**. Số khớp với lúc train. | Kaggle GPU T4 | `04_results/predictions/`, `metrics_all.json` |
| RAF-DB giữ màu vs chuyển xám | **Đã hoàn thành** | Kaggle GPU T4 | `01_pipeline/raf_color_vs_gray*.csv` |
| Chọn cách cắt ROI cho video | **Đã hoàn thành** | i7-1255U | `05_realtime/crop_study.csv` |
| So sánh realtime hai pipeline trên cùng video | **Đã hoàn thành** | i7-1255U, chỉ CPU | `05_realtime/realtime_*` |
| Ảnh chụp giao diện | **Đã hoàn thành** | Trình duyệt Chromium tự động, backend local | `05_realtime/ui_*.png` |
| Tổng hợp so sánh hai pipeline (kèm KTC 95%) | **Đã hoàn thành** | i7-1255U, tính lại từ các file trên | `06_pipeline_comparison/` |

## 1. Phiên bản mã nguồn

- Repo `emotion-classification`, nhánh `feat/thuc-nghiem-bao-cao`, tách từ `main` tại `d55291f`.
  - `5c1be35`: pipeline của app (cắt vuông, chuyển xám) và model `effnet_B`.
  - `da1c9f9`: script thí nghiệm và số liệu gốc trong `ai-service/experiments/`.
  - Thư mục `report_assets/` được commit ngay sau hai commit này.
- Hai sửa đổi được làm khi review code, **sau** khi đã đo. Số trong thư mục này chưa đo lại:
  - `benchmark_realtime.py` không còn tính thời gian phân lớp của 3 khung khởi động vào `classify_ms_per_face`. Tính lại từ `realtime_frames.csv` thì chỉ lệch dưới 0,1 ms/mặt (54,93 → 54,91 và 64,99 → 64,91); số đã làm tròn trong báo cáo không đổi.
  - `eval_face_detection.py` khôi phục số luồng OpenCV trước khi đo thời gian. Cột thời gian WIDER hiện tại vẫn là bản Haar chạy 1 luồng (mục 5).
- Thay đổi so với commit gốc đã có trong số liệu:
  - `ai-service/realtime_emotion.py`: thêm `square_crop`, dùng trong `EmotionPipeline.predict`. Box trả về giao diện vẫn là box YOLO gốc.
  - `ai-service/models/efficientnet_b2_fer2013.pth`, `emotion_effnet.onnx` và `.onnx.data` được thay bằng checkpoint `effnet_B`. File ONNX xuất bằng `export_to_onnx.py`. Khi kiểm tra trên cùng đầu vào, logit lệch tối đa 7,6·10⁻⁶ so với PyTorch và argmax trùng 100%.
  - `ai-service/experiments/` (mới): `train_classifier.py`, `report_eval.py`, `eval_face_detection.py`, `benchmark_realtime.py`, `report_figures.py`, cùng `results/` và `checkpoints/`. Checkpoint không nằm trong git.

## 2. Bộ dữ liệu

| Bộ dữ liệu | Dùng để | Chi tiết |
|---|---|---|
| **FER2013** (Kaggle `msambare/fer2013`) | Train, val, test phân lớp (trong miền) | Ảnh xám 48×48. Train gốc 28.709 ảnh được tách **10% làm validation, phân tầng theo lớp, seed 42** (`sklearn.model_selection.train_test_split(stratify=...)`), còn 25.838 train / 2.871 val. Test giữ nguyên 7.178 ảnh và chỉ dùng một lần ở cuối. Thứ tự nhãn, cũng là thứ tự đầu ra của mô hình: `angry, disgust, fear, happy, neutral, sad, surprise`. |
| **RAF-DB basic** (Kaggle `shuvoalok/raf-db-dataset`) | Test ngoài miền, không dùng để train | 3.068 ảnh test màu, **mặt đã căn chỉnh sẵn 100×100 của bộ dữ liệu, không qua detector**, nên 100% ảnh được xử lý. Bảng ánh xạ nhãn: `03_data_training/raf_label_mapping.csv`. |
| **WIDER FACE val** (Kaggle `mksaad/wider-face-a-face-detection-benchmark`) | So sánh detector | Tập val chính thức: 3.226 ảnh, 39.112 mặt hợp lệ. Mặt đánh dấu `invalid` bị bỏ qua. YOLO của dự án chỉ train trên WIDER train. |
| **RAVDESS** (Livingstone & Russo 2018, Zenodo, CC BY-NC-SA 4.0) | Video realtime có nhãn | Clip lời nói, bỏ âm thanh. Video benchmark ghép 14 clip của **diễn viên 01–02**, 7 biểu cảm mỗi người, cường độ mạnh (neutral chỉ có mức thường): 1.620 khung 1280×720, ~29,8 fps. Video để chọn cách cắt dùng **diễn viên 03–04** (1.583 khung). Tên clip theo dạng `kênh-giọng-cảm xúc-cường độ-câu-lần-diễn viên`. |

## 3. Checkpoint

| Tên | Kiến trúc | Chọn checkpoint bằng | Dùng ở đâu |
|---|---|---|---|
| `effnet_B` | EfficientNet-B2, aug + Weighted CE | **val Macro-F1** (epoch 17) | **Mô hình đang chạy trong ứng dụng** (`ai-service/models/emotion_effnet.onnx`) |
| `effnet_A` | EfficientNet-B2, aug + CE thường | val Macro-F1 (epoch 18) | Đối chứng cho trọng số lớp |
| `cnn_aug_w` | CNN tự xây, aug + Weighted CE | val Macro-F1 (epoch 55) | Baseline realtime (`cnn_aug_w.onnx`) |
| `cnn_aug` / `cnn_noaug` | CNN tự xây | val Macro-F1 (epoch 41 / 22) | Đối chứng augmentation, trọng số lớp |
| `old_effnet` | EfficientNet-B2 cũ của notebook `efficientnet-b02.ipynb` | ⚠ **tập TEST** (lịch lr, dừng sớm và checkpoint đều theo test) | Chỉ để đối chiếu. Số FER 0,713 của nó **lạc quan**, không dùng để so sánh. |
| `face_yolo.onnx` (từ `best.pt`) | YOLOv8n 1 lớp `face`, train trên WIDER train | (detector) | Cả ứng dụng và đánh giá WIDER |

File `.pth` nằm ở `ai-service/experiments/checkpoints/` trên máy phát triển và trong output của các kernel Kaggle. Chúng không được đưa vào git vì dung lượng lớn.

## 4. Lệnh chạy để tái tạo

```bash
# 1) Train (Kaggle, GPU T4, internet bật). Sửa RUNS = ["effnet_B"] (hoặc effnet_A | cnn_aug | cnn_noaug | cnn_aug_w).
#    Gắn dataset msambare/fer2013 + shuvoalok/raf-db-dataset. Script dừng ngay nếu không thấy GPU.
python ai-service/experiments/train_classifier.py

# 2) Đánh giá lại mọi checkpoint, xuất dự đoán từng ảnh, model summary, số tham số (Kaggle, GPU).
#    Đầu vào: 2 dataset trên + output của các kernel train + dataset chứa model cũ.
python ai-service/experiments/report_eval.py

# 3) Haar vs YOLOv8n trên WIDER FACE val (Kaggle, CPU)
python ai-service/experiments/eval_face_detection.py

# 4) Realtime trên i7-1255U (chạy trong ai-service/experiments/)
python benchmark_realtime.py --cnn-pth checkpoints/cnn_aug_w.pth \
    --inputs ravdess_benchmark.mp4 --segments segments.csv \
    --out realtime_results.json --csv-out realtime_benchmark.csv --frames-out realtime_frames.csv
#    RAM từng pipeline, mỗi pipeline một tiến trình riêng:
python benchmark_realtime.py --only ours     --inputs ravdess_benchmark.mp4 --segments segments.csv --max-frames 300 --out ours.json
python benchmark_realtime.py --only baseline --cnn-onnx checkpoints/cnn_aug_w.onnx \
    --inputs ravdess_benchmark.mp4 --segments segments.csv --max-frames 300 --out baseline.json

# 5) Chọn cách cắt ROI (script đã dùng được lưu ở results/crop_study_script.py)
python results/crop_study_script.py ravdess_val.mp4 segments_val.csv 4     # diễn viên 03–04: CHỌN
python results/crop_study_script.py ravdess_benchmark.mp4 segments.csv 5   # diễn viên 01–02: KIỂM TRA

# 6) Sinh lại toàn bộ thư mục này (bảng + hình)
python report_figures.py --fer <fer2013> --raf <raf-db/DATASET> --eval <output report_eval> \
    --rt <thư mục benchmark> --rt-before <benchmark trước khi cắt vuông> --rt-ram <thư mục ours.json/baseline.json> \
    --video ravdess_benchmark.mp4 --segments segments.csv --pipeline-frame 974 \
    --wider-img <ảnh WIDER val> --wider-gt wider_face_val_bbx_gt.txt \
    --wider-pick 29_Students_Schoolkids_Students_Schoolkids_29_84.jpg
# Chỉ dựng lại phần tổng hợp so sánh (đọc các file đã có trong thư mục này):
python report_figures.py --only compare
```

## 5. Cấu hình đo

**Phát hiện mặt (WIDER FACE val).**
- Box được tính là đúng khi IoU ≥ 0,5 với một mặt thật, ghép tham lam theo điểm số giảm dần. Box trùng vùng `invalid` không bị tính đúng hay sai.
- AP@0.5 được tính theo kiểu VOC, là diện tích dưới đường Precision–Recall đã nội suy.
- Precision, Recall và F1 đo ở **ngưỡng chạy thật**:
  - YOLO: conf ≥ 0,4, imgsz 640, NMS IoU 0,7.
  - Haar: `scaleFactor 1,1`, `minNeighbors 5`, `minSize 24×24`, sau `equalizeHist`.
- Nhóm kích thước theo cạnh = √(w·h) của mặt thật: **nhỏ < 32 px, vừa 32–96 px, lớn ≥ 96 px**.
- Thời gian mỗi ảnh đo trên Kaggle CPU kernel (cấu hình mặc định 4 lõi; model CPU cụ thể không được ghi lại), 1 tiến trình, chưa gồm thời gian đọc ảnh.
- ⚠ **Không dùng cột thời gian này để so tốc độ Haar với YOLO.** Script import Ultralytics trước khi chạy Haar, mà Ultralytics đặt OpenCV về 1 luồng khi import. Vì vậy Haar chạy 1 luồng còn YOLO (PyTorch) dùng đủ lõi. Đo lại trên i7-1255U với 12 ảnh WIDER: Haar 437 ms/ảnh khi 1 luồng, 74 ms/ảnh khi 12 luồng. Phép so tốc độ công bằng nằm ở `05_realtime/` (cùng máy, cùng 12 luồng OpenCV): Haar 60 ms, YOLO 166 ms mỗi khung 1280×720. Script đã được sửa để lần chạy sau khôi phục số luồng và ghi lại vào khối `timing` của JSON; số hiện tại chưa chạy lại.

**Phân lớp.** Cả năm lượt dùng chung một quy trình:
- Optimizer Adam, lr 0,001, weight decay 1e-4, batch 64, AMP.
- ReduceLROnPlateau và dừng sớm theo **val loss**.
- Lưu checkpoint có **val Macro-F1** cao nhất.

Chi tiết từng lượt ở `02_models/training_config.csv`.

- **Weighted CE:** w_c = √(N / (K·n_c)), sau đó chuẩn hoá để trung bình 7 trọng số bằng 1. Ở đây N = 25.838 ảnh train sau khi tách, K = 7 và n_c là số ảnh lớp c trong train.
- **Lượt dùng loss nào:** `cnn_aug_w` và `effnet_B` dùng Weighted CE. Các lượt còn lại dùng Cross-Entropy thường.

**RAF-DB màu/xám.**
- Hai chế độ dùng cùng checkpoint, cùng danh sách 3.068 ảnh và cùng vùng mặt (ảnh đã căn chỉnh sẵn của RAF-DB).
- Chế độ "xám" là BGR → xám → lặp 3 kênh, giống `preprocess_face`.
- Không có ảnh nào mất vì không phát hiện được mặt.
- CNN luôn nhận ảnh xám, nên chỉ có một chế độ.

**Realtime.** Môi trường đo:
- Intel Core i7-1255U (10 nhân, 12 luồng, 15,3 GB RAM), Linux, **chỉ CPU**, governor `powersave`.
- ONNX Runtime 1.23.2 với `CPUExecutionProvider`. OpenCV 4.13.0 chạy 12 luồng cho cả hai pipeline.

Cách chạy:
- Hai pipeline chạy lần lượt trên **cùng video đã lưu** (1.620 khung 1280×720).
- **Không bỏ khung**, batch 1. Bỏ 3 khung khởi động, nên mỗi pipeline có 1.617 khung đo.

Định nghĩa các chỉ số:
- **Latency:** từ lúc có khung đã giải mã đến lúc phân lớp xong mọi mặt trong khung.
- **ms phát hiện / khung:** thời gian gọi detector.
- **ms phân lớp / mặt:** cắt ROI, tiền xử lý và chạy mô hình cho một mặt.
- **Tỉ lệ tìm thấy mặt:** số khung có ít nhất một mặt chia cho số khung đo. Trong video này mặt xuất hiện ở mọi khung.
- **Đổi nhãn / giây:**
  - Nhãn của khung lấy từ mặt lớn nhất.
  - Chỉ đếm số lần đổi giữa hai khung liên tiếp trong cùng một đoạn giữ nguyên biểu cảm, không đếm qua ranh giới đoạn.
  - Kết quả chia cho tổng thời lượng các đoạn.
- **RAM đỉnh:** RSS lớn nhất của tiến trình, tính bằng MB. Số dùng để so sánh là cột `ram_peak_mb_isolated`: mỗi pipeline được đo trong **tiến trình riêng** (300 khung đầu, `realtime_ram_isolated.csv`). Cột `ram_peak_mb_shared_process` là RSS của lần chạy chung, khi cả hai pipeline nằm trong một tiến trình, nên không dùng để so sánh.
- **CPU:** `psutil` cpu_percent trung bình suốt lần chạy, tính theo % của một luồng logic. Ví dụ 1.158% tương đương khoảng 11,6 trên 12 luồng đang bận.
- **Accuracy / F1:**
  - "Theo khung": mỗi khung mang nhãn của đoạn chứa nó (`video_segments.csv`).
  - "Theo đoạn": lấy nhãn chiếm đa số trong đoạn rồi so với nhãn đoạn.

## 6. Ý nghĩa từng file

### `01_pipeline/`: pipeline và tiền xử lý
| File | Nội dung |
|---|---|
| `pipeline_config.csv` | Từng bước của hai hệ thống: thao tác, tham số (ngưỡng, kích thước, chuẩn hoá), hàm và checkpoint tương ứng |
| `fig01_pipeline_overview.png/.svg` | Sơ đồ luồng của hai hệ thống |
| `fig02_pipeline_steps.png` | Một khung đi qua từng bước của hệ thống đề xuất |
| `raf_color_vs_gray.csv` | Accuracy, Macro-F1 và Weighted-F1 của mỗi checkpoint ở hai chế độ, kèm số ảnh xử lý được và nguồn ROI |
| `raf_color_vs_gray_changed_effnet_B.csv` | 979 ảnh RAF-DB mà `effnet_B` đổi nhãn giữa hai chế độ: nhãn thật, nhãn và confidence ở mỗi chế độ |
| `fig03_raf_color_vs_gray_examples.png` | 8 ví dụ lấy từ file trên |

### `02_models/`: kiến trúc
| File | Nội dung |
|---|---|
| `cnn_summary.txt`, `effnet_b2_summary.txt` | Model summary (torchinfo) của đúng cấu hình đã train: thứ tự lớp, số kênh, kích thước tensor, head |
| `params.csv` | Tổng số tham số và số tham số được cập nhật: CNN 7.050.055, EfficientNet-B2 7.710.857 (fine-tune toàn mạng). Kèm nguồn pretrained và cấu trúc head. |
| `training_config.csv` | Cấu hình huấn luyện của 5 lượt và `old_effnet`: loss, optimizer, lr, batch, weight decay, scheduler, dừng sớm, tiêu chí checkpoint, epoch chọn, thời gian |

### `03_data_training/`: dữ liệu và huấn luyện
| File | Nội dung |
|---|---|
| `class_distribution.csv` | `split, class_name, count, percentage` cho train/val sau khi tách và cho test. Script đã kiểm tra số đếm khớp với log train. |
| `class_weights.csv` | Số ảnh train từng lớp, trọng số thô √(N/(K·n_c)) và trọng số sau khi chuẩn hoá về trung bình 1 |
| `raf_label_mapping.csv` | Ánh xạ nhãn RAF-DB (1–7) sang nhãn và chỉ số của mô hình, kèm số ảnh test |
| `logs/<lượt>_history.csv` | Log từng epoch: lr, train/val loss, train/val accuracy, val Macro-F1, thời gian. Cột `selected_checkpoint` = 1 ở epoch được chọn. |
| `fig04`–`fig08` | Xem chú thích ở mục 7 |

### `04_results/`: kết quả và phân tích lỗi
| File | Nội dung |
|---|---|
| `detection_results.json` | Kết quả gốc của lần đo WIDER: TP/FP/FN, AP, recall theo kích thước, thời gian, tham số |
| `detection_summary.csv` | Bảng tóm tắt của file trên, gồm điểm vận hành và CPU. Cột `timing_comparable` = `không` và `timing_note` giải thích vì sao `ms_per_image` không dùng để so tốc độ (mục 5) |
| `pr_curve_detection_kaggle.png` | Đường Precision–Recall xuất thẳng từ kernel đánh giá, giữ nguyên style matplotlib mặc định |
| `predictions/<model>.csv` | **Dự đoán từng ảnh** của mọi checkpoint trên `fer_test`, `raf_gray` (và `raf_color` với EfficientNet): `image_id, dataset, true_label, predicted_label, confidence, p_<7 lớp>, model, checkpoint` |
| `metrics_all.json` | Metric tính lại từ chính các file dự đoán: accuracy, Macro-F1, Weighted-F1, P/R/F1 từng lớp, confusion matrix |
| `classification_summary.csv` | Mỗi hàng là một (model, bộ dữ liệu), gắn checkpoint, cách chọn checkpoint và trong miền/ngoài miền |
| `per_class_metrics.csv` | Precision, Recall, F1, support từng lớp, theo model và bộ dữ liệu |
| `confusable_pairs.csv` | 6 chiều nhầm cao nhất của mỗi (model, bộ dữ liệu): số ảnh nhầm, tổng ảnh thật của lớp gốc, tỉ lệ, tỉ lệ chiều ngược lại |
| `fig09`–`fig14` | Xem chú thích ở mục 7 |

### `05_realtime/`: ứng dụng và realtime
| File | Nội dung |
|---|---|
| `realtime_benchmark.csv` | Một hàng mỗi pipeline: latency mean/p50/p95, FPS, ms phát hiện/khung, ms phân lớp/mặt, tỉ lệ tìm thấy mặt, đổi nhãn/giây, RAM (riêng và chung), CPU, accuracy/F1 theo khung và theo đoạn |
| `realtime_results.json` | Bản đầy đủ của bảng trên, kèm khối `environment` (CPU, luồng, phiên bản thư viện, độ phân giải, fps, bỏ khung) |
| `realtime_frames.csv` | Log **từng khung** của hai pipeline: đoạn, nhãn thật, số mặt, latency, ms phát hiện, ms phân lớp, nhãn dự đoán, confidence |
| `realtime_ram_isolated.csv` | RAM sau khi nạp mô hình và RAM đỉnh của mỗi pipeline khi chạy trong tiến trình riêng |
| `video_segments.csv` | 14 đoạn của video benchmark: clip gốc, diễn viên, nhãn, khung đầu/cuối |
| `crop_study.csv` | Accuracy và Macro-F1 theo cách cắt ROI × detector × classifier, trên tập chọn (diễn viên 03–04) và tập kiểm tra (01–02) |
| `truoc_khi_cat_vuong/` | Kết quả realtime **trước** khi áp dụng cắt vuông (box YOLO gốc), giữ để đối chiếu |
| `fig15`–`fig17`, `ui_*.png` | Xem chú thích ở mục 7 |

### `06_pipeline_comparison/`: tổng hợp so sánh hai pipeline
| File | Nội dung |
|---|---|
| `pipeline_comparison.csv` | Một hàng mỗi chỉ số, gom từ ba tầng: phát hiện mặt (WIDER), phân lớp trên ảnh mặt cắt sẵn (`cnn_aug_w` và `effnet_B`), toàn pipeline realtime (RAVDESS). Có giá trị hai bên, hướng tốt hơn, tỉ số, chênh lệch, **KTC 95% của chênh lệch**, bên tốt hơn, điều kiện đo và file nguồn |
| `fig18_pipeline_comparison.png/.svg` | Hình tóm tắt của bảng trên |

Cách đọc cột `winner` và KTC:
- **Phân lớp:** bootstrap ghép cặp theo ảnh (cùng danh sách ảnh cho hai mô hình, 2.000 lần lấy lại).
- **Realtime (độ đúng, đổi nhãn, tìm thấy mặt):** bootstrap theo **đoạn video** (14 đoạn, ghép cặp hai pipeline), vì các khung trong một đoạn phụ thuộc nhau. Video chỉ có 2 diễn viên nên KTC này vẫn còn lạc quan.
- Khi KTC 95% chứa 0, ghi `chưa phân biệt được`.
- Số đo chỉ có một lần (tốc độ, RAM, CPU) và số tổng WIDER không có KTC; khi đó chênh dưới 10% cũng ghi `chưa phân biệt được`.
- `diff_better_direction` > 0 nghĩa là hệ đề xuất tốt hơn, với chỉ số "thấp hơn là tốt" đã đổi dấu. `ci95_*` là KTC của chính cột này.
- Các hàng `in_figure` = `không` chỉ có trong CSV: thời gian/ảnh WIDER (không so sánh được, mục 5) và latency trung bình (trùng với FPS).

`_facts.json` ghi vài con số mà script sinh hình dùng để tự kiểm tra (khung minh hoạ, ảnh WIDER được chọn, hai chiều nhầm lớn nhất).

## 7. Chú thích hình (mỗi hình một câu)

| Hình | Chú thích |
|---|---|
| `fig01_pipeline_overview` | Sơ đồ luồng của hai hệ thống, vẽ theo cấu hình đang chạy (`pipeline_config.csv`). Cần thấy hai luồng khác nhau ở detector, cách cắt ROI (vuông hay nguyên box), kích thước đầu vào (260 hay 48) và cách chuẩn hoá. |
| `fig02_pipeline_steps` | Khung số 974 của video benchmark RAVDESS (diễn viên 02, đoạn happy) đi qua đúng `EmotionPipeline` của ứng dụng. Cần thấy kích thước ở từng bước: box YOLO 328×439 (conf 0,91) được mở thành ROI vuông 439×439, chuyển xám, resize 260×260 và cho happy 99,8%. |
| `fig03_raf_color_vs_gray_examples` | Cùng checkpoint `effnet_B` và cùng ảnh mặt đã căn chỉnh của RAF-DB test, chạy hai lần: giữ màu và chuyển xám. 6 ảnh đầu được chuyển xám sửa thành đúng, 2 ảnh cuối thì ngược lại. Trên toàn tập, 979/3.068 ảnh đổi nhãn: 515 chỉ đúng khi xám, 149 chỉ đúng khi giữ màu. |
| `fig04_class_distribution` | Số ảnh từng lớp FER2013 ở train và val sau khi tách 10% phân tầng (seed 42), và ở test. Cần thấy happy nhiều gấp 16,6 lần disgust, và tỉ lệ các lớp như nhau giữa train và val. |
| `fig05_augmentation` | Một ảnh FER2013 train (lớp happy) đi qua đúng các phép trong `train_classifier.build_tf`: lật ngang, xoay ±15°, dịch 10%, độ sáng/tương phản ±20%. Hàng dưới là 4 lần lấy mẫu ngẫu nhiên cả chuỗi. Cần thấy biến thể thay đổi hình học và ánh sáng nhưng vẫn giữ biểu cảm. |
| `fig06_curves_aug_vs_noaug` | Train/val loss theo epoch của CNN tự xây khi không và có augmentation, cùng tập val 10% độc lập. Ở epoch được chọn, train và val accuracy chênh 26,3 điểm khi không có aug, chỉ còn 1,4 điểm khi có aug. |
| `fig07_curves_all_runs` | Log theo epoch của 5 lượt chạy (loss, accuracy, val Macro-F1). Đường dọc là epoch được chọn theo val Macro-F1. Cần thấy EfficientNet-B2 hội tụ sau khoảng 10–17 epoch, còn CNN cần khoảng 40–55 epoch. |
| `fig08_class_weight_effect` | Precision và Recall từng lớp trên FER2013 test của hai cặp chỉ khác hàm loss (`cnn_aug` ↔ `cnn_aug_w`, `effnet_A` ↔ `effnet_B`). Recall disgust tăng 10 và 8 điểm, đổi lại precision disgust của CNN giảm 23 điểm. |
| `fig09_recall_by_face_size` | Recall theo kích thước mặt của Haar và YOLOv8n trên WIDER FACE val chính thức (3.226 ảnh, 39.112 mặt hợp lệ, IoU ≥ 0,5, ngưỡng chạy thật). Cần thấy YOLO hơn ở mọi nhóm, cách biệt lớn nhất ở mặt vừa (0,86 so với 0,39). |
| `fig10_haar_vs_yolo_same_image` | Ảnh WIDER FACE val `29_Students_Schoolkids_Students_Schoolkids_29_84.jpg` qua hai detector, ngưỡng như khi chạy thật. Haar chỉ bắt 1/6 mặt (các mặt nằm nghiêng hoặc ngược) và báo nhầm 2 vùng. YOLOv8n bắt đủ 6/6. Khung đỏ nét đứt là mặt bị bỏ sót. |
| `fig11_cnn_vs_effnet_metrics` | Accuracy và Macro-F1 của CNN tự xây và EfficientNet-B2 cùng công thức (aug + Weighted CE, checkpoint chọn trên val), trên FER2013 test và RAF-DB test xám. EfficientNet-B2 hơn rõ trong miền (Macro-F1 0,686 so với 0,647); ngoài miền hai mạng gần ngang nhau. |
| `fig12_confusion_fer_test` | Ma trận nhầm lẫn chuẩn hoá theo hàng nhãn thật trên FER2013 test (7.178 ảnh) của `cnn_aug_w` và `effnet_B`, cùng thứ tự nhãn và thang màu 0–1. Cần thấy các chiều fear → sad, sad → neutral và disgust → angry. |
| `fig13_confusion_raf_gray` | Như hình 12 nhưng trên RAF-DB test xám (3.068 ảnh, ngoài miền). Disgust gần như không được nhận ra (recall 4–6%), fear hay bị đoán thành happy hoặc angry, surprise bị kéo về neutral. |
| `fig14_confusable_examples` | Ảnh FER2013 test bị `effnet_B` đoán sai theo hai chiều nhầm nhiều nhất: fear → sad (202/1.024 ảnh) và sad → neutral (193/1.247), xếp theo confidence giảm dần. Nhiều ảnh mơ hồ ngay cả với người xem. |
| `pr_curve_detection_kaggle` | Đường Precision–Recall của hai detector trên WIDER FACE val, xuất thẳng từ kernel đánh giá (IoU 0,5). Đường của YOLOv8n nằm trên đường của Haar, và Haar dừng ở recall 0,15. Lưu ý: hình này giữ màu mặc định của matplotlib (Haar xanh, YOLO cam), **ngược** với quy ước của các hình khác. Kernel không lưu điểm của đường cong nên không vẽ lại được theo style chung; nếu cần, có thể bỏ hình này vì AP đã có ở `fig09`. |
| `fig15_realtime_speed` | Phân bố latency mỗi khung và thời gian theo tầng của hai pipeline trên cùng video RAVDESS 1.620 khung 1280×720, i7-1255U chỉ CPU, không bỏ khung. Baseline nhanh hơn (125 so với 221 ms) chủ yếu vì Haar phát hiện nhanh hơn YOLO; thời gian phân lớp mỗi mặt gần bằng nhau. |
| `fig16_realtime_label_timeline` | Nhãn dự đoán từng khung của hai pipeline đặt cạnh nhãn đoạn trên video RAVDESS, màu theo bảng màu của ứng dụng. Baseline đúng nhiều khung hơn (0,547 so với 0,449, nhưng KTC 95% của chênh lệch là −0,29 đến +0,11 nên chưa khẳng định được với 14 đoạn), còn nhãn nhảy gần gấp đôi (5,17 so với 2,64 lần/giây, khác biệt rõ). |
| `fig17_crop_study` | Accuracy theo khung với từng cách cắt ROI: chọn trên video diễn viên 03–04, rồi kiểm tra trên video benchmark diễn viên 01–02. Cắt vuông nâng EfficientNet-B2 từ 0,558 lên 0,583 trên tập chọn và từ 0,392 lên 0,448 trên tập kiểm tra. |
| `fig18_pipeline_comparison` | Bảng điểm hai pipeline gom từ WIDER FACE val, FER2013 test / RAF-DB xám (ảnh mặt cắt sẵn) và video RAVDESS trên i7-1255U; mỗi thanh là tỉ số theo hướng tốt hơn trên thang log, xám khi KTC 95% của chênh lệch chứa 0. Cần thấy hệ đề xuất thắng rõ ở phát hiện mặt, FER2013 và độ ổn định nhãn; baseline thắng ở tốc độ và RAM; độ đúng trên RAVDESS và trên RAF-DB chưa phân biệt được. |
| `ui_01_webcam_realtime` | Trang Trực tiếp của ứng dụng, cửa sổ 1440×900. Webcam được giả lập bằng clip RAVDESS diễn viên 02 biểu cảm happy (ghi đè `getUserMedia` trong trình duyệt tự động; backend và mô hình là thật). Cần thấy box YOLO, nhãn Happy 100%, độ trễ khoảng 276 ms (3,6 fps) và dòng thời gian cảm xúc. |
| `ui_02_upload_image` | Trang Phân tích với ảnh tải lên là khung 370 của video RAVDESS (diễn viên 01, angry, 1280×720). Cần thấy box, nhãn Angry 100% và đủ xác suất 7 lớp; thời gian xử lý 131 ms. |
| `ui_03_multi_face` | Ảnh nhóm WIDER FACE val `29_Students_Schoolkids_Students_Schoolkids_29_84.jpg` (1024×684) tải lên trang Phân tích. YOLO bắt đủ 6 mặt nằm nhiều hướng trong 336 ms. Hai mặt xoay ngược hoặc nghiêng nhận Neutral 53% và Sad 63% dù đang cười, vì classifier chỉ học mặt thẳng đứng. |
| `ui_04_multi_face_duplicate_box` | Cùng trang với ảnh WIDER `12_Group_Large_Group_12_Group_Large_Group_12_448.jpg`. Một mặt bị YOLO trả hai box có IoU 0,69, dưới ngưỡng NMS 0,7 nên không bị gộp, vì vậy 5 người hiện 6 nhãn. Đây là hạn chế đã ghi trong `docs/05` mục 6. |

## 8. Trả lời nhanh ba cặp thí nghiệm (FER2013 test)

- **`cnn_noaug` → `cnn_aug` (augmentation).**
  - Không có aug, train acc đạt 0,925 còn val acc chỉ 0,662. Val loss thấp nhất ở epoch 12 (0,982), sau đó tăng lên 1,283.
  - Có aug, train acc 0,702 và val acc 0,689: hai đường đi sát nhau.
  - Macro-F1 test tăng 0,655 → 0,661. Ngoài miền (RAF xám) tăng 0,397 → 0,462.
- **`cnn_aug` → `cnn_aug_w` (thêm trọng số lớp).**
  - Disgust: recall 0,577 → 0,676, nhưng precision 0,744 → 0,517, F1 0,650 → 0,586.
  - Fear: recall 0,431 → 0,447, precision 0,555 → 0,523.
  - Các lớp khác thay đổi ±0,03. Macro-F1 giảm 0,661 → 0,647.
- **`effnet_A` → `effnet_B` (cùng thay đổi trên EfficientNet-B2).**
  - Hiệu ứng có xuất hiện: recall disgust 0,595 → 0,676 trong khi precision chỉ giảm 0,767 → 0,750, nên F1 disgust tăng 0,670 → 0,711.
  - Fear gần như không đổi (recall 0,480 → 0,488).
  - Macro-F1 tăng 0,678 → 0,686. RAF xám tăng 0,626 / 0,474 → 0,651 / 0,480.

## 9. Lưu ý khi viết

- Kết luận so sánh nên lấy từ `06_pipeline_comparison/`, vì bảng đó có KTC:
  - **Hệ đề xuất tốt hơn rõ:** phát hiện mặt ngoài đời thực (WIDER, AP gấp 4,8 lần), FER2013 test (Accuracy +0,023, Macro-F1 +0,039, KTC không chứa 0), độ ổn định nhãn (đổi nhãn ít hơn gần một nửa).
  - **Baseline tốt hơn rõ:** tốc độ (8,0 so với 4,5 fps, chủ yếu do khâu phát hiện) và RAM (233 so với 603 MB).
  - **Chưa phân biệt được:** độ đúng trên video RAVDESS (baseline 0,547 so với 0,449 theo khung, 8/14 so với 7/14 đoạn) và độ đúng ngoài miền trên RAF-DB. Không nên viết "baseline đúng hơn trên video"; nên viết "baseline cao hơn trên mẫu này nhưng khác biệt chưa có ý nghĩa thống kê với 14 đoạn của 2 diễn viên".
- Không dùng thời gian/ảnh trên WIDER (1.046 so với 125 ms) để nói YOLO nhanh hơn Haar (xem mục 5).
- RAVDESS là dữ liệu diễn xuất trên nền trắng, nên không thay thế được đánh giá trên webcam thật.
- `old_effnet` từng được chọn checkpoint bằng tập test, nên không đặt nó ngang hàng với các lượt khác.
- Ảnh RAVDESS dùng theo giấy phép CC BY-NC-SA 4.0 (Livingstone & Russo, 2018), cần trích nguồn khi đưa vào báo cáo.
