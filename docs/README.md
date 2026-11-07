# Tài liệu dự án — Nhận diện cảm xúc khuôn mặt (Emora)

Thư mục này chỉ chứa tài liệu `.md`: đặc tả hệ thống và báo cáo về khai thác dữ liệu ảnh.

| # | Tài liệu | Nội dung |
|---|---|---|
| 1 | [01-dac-ta-he-thong.md](01-dac-ta-he-thong.md) | Spec: mục tiêu, yêu cầu chức năng/phi chức năng, kiến trúc, API REST/WebSocket, CSDL |
| 2 | [02-du-lieu-anh.md](02-du-lieu-anh.md) | Mô tả 2 bộ dữ liệu ảnh (FER2013, WIDER FACE): cấu trúc, phân bố lớp, đặc điểm, vấn đề |
| 3 | [03-quy-trinh-khai-thac-du-lieu-anh.md](03-quy-trinh-khai-thac-du-lieu-anh.md) | Quy trình khai thác dữ liệu ảnh từ đầu đến cuối (thu thập → tiền xử lý → học → đánh giá → triển khai → tri thức) |
| 4 | [04-ky-thuat-khai-thac.md](04-ky-thuat-khai-thac.md) | Toàn bộ kỹ thuật dùng: tiền xử lý, tăng cường dữ liệu, CNN/transfer learning, YOLO, NMS, ONNX, lấy mẫu video, tổng hợp log |
| 5 | [05-bao-cao-thuc-nghiem.md](05-bao-cao-thuc-nghiem.md) | Báo cáo thực nghiệm: cấu hình huấn luyện, kết quả đo được, đánh giá, hạn chế, hướng cải tiến |
| 6 | [06-huong-dan-chay-va-test.md](06-huong-dan-chay-va-test.md) | Chạy local, URL UI, kịch bản test thủ công + tự động |
| 7 | [07-khai-thac-du-lieu-khi-huan-luyen.md](07-khai-thac-du-lieu-khi-huan-luyen.md) | Đọc từng cell 2 notebook: dữ liệu được nạp, biến đổi, chia tập, huấn luyện, đánh giá ra sao + lỗi phát hiện & cách sửa |

Đọc nhanh: **01 → 03 → 05**. Cần chi tiết kỹ thuật: **04**. Train lại model: **07**.
