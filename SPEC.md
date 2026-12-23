# Hệ thống nhận dạng giấy tờ

## Phạm vi

Ứng dụng web cục bộ nhận ảnh JPG/PNG và PDF, nhận dạng các dòng chữ, đoán loại giấy tờ và trích xuất trường thông tin. Dữ liệu và mô hình ở trên máy, không gửi ra dịch vụ ngoài.

Các loại được hỗ trợ:

- Văn bản hành chính: cơ quan ban hành, số/ký hiệu, địa danh, ngày ban hành, loại văn bản, trích yếu, nơi nhận, người ký, chức vụ.
- Căn cước công dân: số, họ tên, ngày sinh, giới tính, quốc tịch, quê quán, nơi thường trú, có giá trị đến.
- Giấy phép lái xe: số, họ tên, ngày sinh, quốc tịch, nơi cư trú, hạng, ngày cấp, có giá trị đến (ngày hoặc "Không thời hạn").
- Giấy khai sinh: số, họ tên, ngày sinh, giới tính, nơi sinh, dân tộc, quốc tịch, họ tên cha, họ tên mẹ, ngày đăng ký.

## Cách dùng

Trang danh sách cho phép tải tệp, tìm kiếm, lọc theo loại hoặc trạng thái, xuất CSV và xóa giấy tờ. Trang kiểm tra hiển thị ảnh từng trang ở bên trái và các trường có thể sửa ở bên phải. Trường trống hoặc có độ tin cậy thấp được đánh dấu. Có thể đổi loại để trích xuất lại từ các dòng đã lưu, lưu kết quả, xuất JSON và chuyển sang giấy tờ tiếp theo.

## Kỹ thuật

FastAPI phục vụ API và giao diện HTML/CSS/JavaScript thuần. SQLite lưu metadata, dòng OCR và giá trị gốc cùng giá trị đã sửa. Worker nền xử lý tuần tự; công việc còn lại sau khi khởi động lại được tiếp tục. PyMuPDF đọc PDF, OpenCV/Pillow chuẩn bị ảnh, RapidOCR phát hiện dòng và VietOCR nhận dạng tiếng Việt.

## Giới hạn

Ứng dụng chỉ lắng nghe `127.0.0.1`, nhận tệp tối đa 15 MB và PDF tối đa 10 trang. OCR chạy CPU, có thể mất nhiều thời gian ở lần tải mô hình đầu tiên. Kết quả phải được người dùng kiểm tra. Số liệu đánh giá nằm ở `reports/evaluation.md`.
