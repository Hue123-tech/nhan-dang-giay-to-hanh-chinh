# Hệ thống nhận dạng và trích xuất thông tin từ giấy tờ hành chính

Bản nháp đặc tả. Codex viết code theo từng phần; Claude chia việc, xem lại và chạy kiểm tra.

## Phạm vi

Đầu vào: ảnh JPG/PNG hoặc PDF (scan hoặc có sẵn text). Đầu ra: loại giấy tờ, các trường thông tin, độ tin cậy.

| Loại | Trường cần trích xuất |
|---|---|
| Văn bản hành chính (công văn, quyết định, thông báo) | cơ quan ban hành, số/ký hiệu, địa danh, ngày ban hành, loại văn bản, trích yếu, nơi nhận, người ký, chức vụ |
| Căn cước công dân (mặt trước) | số, họ tên, ngày sinh, giới tính, quốc tịch, quê quán, nơi thường trú, có giá trị đến |
| Giấy khai sinh | số, họ tên, ngày sinh, giới tính, nơi sinh, dân tộc, quốc tịch, họ tên cha, họ tên mẹ, ngày đăng ký |

## Ràng buộc

- Chạy trên CPU, RAM 8 GB, không có GPU rời.
- Giấy tờ chứa dữ liệu cá nhân: xử lý hoàn toàn trên máy, không gửi ảnh hay text ra dịch vụ ngoài.
- Dữ liệu mẫu và dữ liệu test là dữ liệu giả, ảnh mẫu đóng dấu "MẪU".

## Kiến trúc

1. `preprocess`: đọc ảnh/PDF, xoay, chỉnh nghiêng, tăng tương phản (OpenCV, PyMuPDF).
2. `ocr`: giao diện `OcrEngine` trả về danh sách dòng `{text, bbox, confidence}`. Phát hiện dòng bằng RapidOCR, nhận dạng tiếng Việt bằng VietOCR. PDF có sẵn text thì đọc thẳng.
3. `classify`: phân loại theo từ khóa và bố cục.
4. `extract`: mỗi loại một bộ trích xuất, dùng nhãn, vị trí dòng và regex; chuẩn hóa ngày về ISO.
5. `api`: FastAPI; tải lên, xem, sửa, xuất JSON/CSV. Lưu bằng SQLite.
6. `web`: một trang tiếng Việt; ảnh gốc bên trái, các trường sửa được bên phải, trường có độ tin cậy thấp được đánh dấu.

## Các phần giao cho Codex

1. Khung dự án, kiểu dữ liệu, `classify`, `extract`, unit test với text OCR giả lập.
2. `preprocess`, `ocr`, bộ sinh ảnh mẫu.
3. `api`, SQLite, `web`.
4. Script đánh giá: CER/WER cho OCR, precision/recall/F1 theo từng trường.

## Hoàn thành khi

- Toàn bộ test chạy qua.
- Tải ảnh mẫu của cả ba loại lên giao diện và nhận được kết quả đúng loại.
- Có bảng số liệu đánh giá. Ghi rõ số liệu đo trên ảnh giả, không đại diện cho ảnh thật.
