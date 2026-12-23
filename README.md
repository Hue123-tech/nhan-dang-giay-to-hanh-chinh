# Nhận dạng giấy tờ

Ứng dụng chạy trên máy để đọc ảnh JPG, PNG hoặc PDF, nhận dạng dòng chữ, đoán loại giấy tờ và điền các trường thông tin. Người dùng có thể kiểm tra, sửa, đổi loại, xuất JSON hoặc CSV và xóa giấy tờ.

Hỗ trợ bốn loại: căn cước công dân, giấy phép lái xe, giấy khai sinh và văn bản hành chính.

## Yêu cầu

- Windows, Python 3.12 và môi trường ảo `.venv`
- CPU và khoảng 8 GB RAM
- Mô hình OCR được tải trước vào thư mục `models`

## Cài đặt

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/download_models.py
```

## Chạy

Chạy `run.bat`, trình duyệt tự mở `http://127.0.0.1:8000/` sau vài giây (nếu trang chưa hiện thì tải lại). Dữ liệu được lưu trong `data/`; đặt biến môi trường `APP_DATA_DIR` để đổi thư mục này.

## Kiểm tra

```powershell
$env:PYTHONUTF8=1
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider -p no:tmpdir -m "not slow" tests
```

Các bài kiểm tra dùng OCR giả. Bài kiểm tra tải mô hình thật được đánh dấu `slow`.

## Cấu trúc

- `app/`: API, SQLite, worker, tiền xử lý, OCR và trích xuất
- `app/static/`: hai trang HTML, CSS và JavaScript thuần
- `scripts/`: tải mô hình, tạo ảnh mẫu, đo độ chính xác
- `samples/`: 24 ảnh mẫu tự tạo, dữ liệu giả, kèm đáp án
- `samples_bo_cuc_khac/`: 4 ảnh tự tạo có cách trình bày khác
- `tests/`: kiểm tra API, lưu trữ và pipeline
- [Báo cáo đánh giá](reports/evaluation.md): kết quả trên dữ liệu mẫu
- [Hướng dẫn bảo vệ](HUONG_DAN_BAO_VE.md): cách demo, câu hỏi hay gặp

## Đo lại độ chính xác

```powershell
.\.venv\Scripts\python.exe scripts/evaluate.py
```

Lệnh này đọc 24 ảnh trong `samples/` bằng mô hình thật và ghi kết quả vào `reports/`, mất khoảng 10 đến 15 phút.

## Giới hạn

Tệp tối đa 15 MB, PDF tối đa 10 trang, mỗi lần chỉ xử lý một giấy tờ. Kết quả OCR cần được kiểm tra lại; ứng dụng không gửi dữ liệu ra ngoài máy.
