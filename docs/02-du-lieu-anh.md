# 02 — Dữ liệu ảnh

Hệ thống dùng **2 bộ dữ liệu ảnh công khai**, mỗi bộ cho một tầng của pipeline. Cả hai được tải từ Kaggle và huấn luyện trên Kaggle GPU (xem `ai-service/notebooks/`).

## 1. FER2013 — phân lớp cảm xúc

| Thuộc tính | Giá trị |
|---|---|
| Nguồn | Kaggle `msambare/fer2013` (bản ảnh PNG chia theo thư mục) |
| Gốc | ICML 2013 Challenges in Representation Learning; ảnh thu thập tự động qua Google Image Search |
| Kích thước ảnh | 48 × 48 pixel, **ảnh xám (grayscale)** |
| Số ảnh | 35.887 — train 28.709 / test 7.178 |
| Số lớp | 7: angry, disgust, fear, happy, neutral, sad, surprise |
| Cấu trúc | `train/<lớp>/*.png`, `test/<lớp>/*.png` → đọc bằng `torchvision.datasets.ImageFolder` |

### Phân bố lớp (bản Kaggle msambare)

| Lớp | Train | Test | Tỉ lệ train |
|---|---:|---:|---:|
| angry | 3.995 | 958 | 13,9% |
| disgust | 436 | 111 | **1,5%** |
| fear | 4.097 | 1.024 | 14,3% |
| happy | 7.215 | 1.774 | **25,1%** |
| neutral | 4.965 | 1.233 | 17,3% |
| sad | 4.830 | 1.247 | 16,8% |
| surprise | 3.171 | 831 | 11,0% |
| **Tổng** | **28.709** | **7.178** | |

### Đặc điểm & vấn đề dữ liệu

1. **Mất cân bằng lớp nặng:** `happy` gấp ~16,5 lần `disgust`. Model có xu hướng thiên về lớp đông (happy/neutral) và gần như bỏ qua `disgust`. Accuracy tổng thể vì thế che giấu hiệu năng kém ở lớp hiếm → cần xem thêm precision/recall/F1 từng lớp và ma trận nhầm lẫn.
2. **Độ phân giải thấp (48×48) và ảnh xám:** chi tiết vi biểu cảm (nếp nhăn mũi của disgust, mắt mở to của fear) dễ mất. Ảnh được phóng lên 260×260 để khớp đầu vào EfficientNet-B2 — phóng to không thêm thông tin, chỉ để tận dụng trọng số ImageNet.
3. **Nhiễu nhãn:** nhãn gán thủ công, có ảnh sai nhãn, ảnh không phải mặt, ảnh hoạt hình, có watermark. Độ chính xác của con người trên FER2013 chỉ khoảng 65 ± 5%.
4. **Nhập nhằng ngữ nghĩa giữa các lớp:** fear ↔ surprise (cùng mở to mắt/miệng), sad ↔ neutral, angry ↔ disgust. Đây là các cặp nhầm lẫn điển hình.
5. **Lệch miền (domain shift) khi triển khai:** model học trên ảnh xám 48×48 đã căn mặt sẵn, nhưng lúc chạy thật nhận **ảnh màu** do YOLO cắt ra từ webcam, góc nghiêng, ánh sáng khác. (`ImageFolder` đọc PNG xám thành 3 kênh giống nhau, nên model chưa từng thấy ảnh màu.) Phần màu đã được khớp: lúc chạy, vùng mặt được chuyển sang xám trước khi đưa vào model.

## 2. WIDER FACE — phát hiện khuôn mặt

| Thuộc tính | Giá trị |
|---|---|
| Nguồn | Kaggle `lylmsc/wider-face-for-yolo-training` (đã chuyển nhãn sang định dạng YOLO) |
| Gốc | WIDER FACE benchmark (32.203 ảnh, 393.703 khuôn mặt), ảnh lấy từ bộ WIDER theo 61 loại sự kiện |
| Phần dùng | 12.880 ảnh (tương ứng tập train gốc của WIDER FACE) |
| Chia lại | Trộn với `random.seed(42)` rồi chia **80/10/10** → train 10.304 / val 1.288 / test 1.288 |
| Số lớp | 1 lớp `face` |
| Mật độ | Tập val: **18.388 khuôn mặt / 1.288 ảnh ≈ 14,3 mặt/ảnh** |

### Định dạng nhãn YOLO

Mỗi ảnh `xxx.jpg` có file `xxx.txt`, mỗi dòng một khuôn mặt:

```
<class_id> <x_center> <y_center> <width> <height>     # toạ độ chuẩn hoá về [0, 1]
0 0.512 0.334 0.041 0.062
```

File cấu hình dataset (`dataset_split.yaml`) sinh trong notebook:

```yaml
path: /kaggle/working/wider_face_split
train: images/train
val: images/val
test: images/test
names: {0: face}
```

Notebook dùng **symlink** thay vì copy ảnh để chia tập (tiết kiệm dung lượng `/kaggle/working`).

### Đặc điểm & vấn đề dữ liệu

1. **Rất nhiều khuôn mặt nhỏ, bị che, mờ, nghiêng** (ảnh đám đông, sự kiện). Đây là lý do WIDER FACE khó và recall thấp hơn nhiều so với precision.
2. **Mật độ đối tượng cao** → NMS và ngưỡng IoU ảnh hưởng mạnh tới kết quả.
3. So với bối cảnh ứng dụng (1–vài khuôn mặt lớn trước webcam), dữ liệu này "khó hơn" thực tế → detector đủ mạnh cho webcam dù mAP trên WIDER không cao.

## 3. Dữ liệu sinh ra khi vận hành

Ngoài dữ liệu huấn luyện, hệ thống sinh ra dữ liệu mới để khai thác:

| Dữ liệu | Nơi lưu | Dạng |
|---|---|---|
| Kết quả nhận diện mỗi frame | Không lưu (trả về client) | `{box, emotion, score, probs}` |
| Log cảm xúc theo thời gian | SQLite `emotion_logs` | `(user_id, ts, emotion, confidence)` mỗi ≤ 2 giây |
| Timeline video | Trả về client | `[{t, emotion, score}]`, 1 mẫu/giây |
| Bản xuất | CSV | `ts, emotion, confidence` |

Ảnh/video gốc của người dùng **không bao giờ được lưu** — chỉ lưu nhãn đã trích xuất.
