# Hướng dẫn bảo vệ bài tập lớn

**Đề tài:** Xây dựng hệ thống nhận dạng và trích xuất thông tin từ giấy tờ hành chính

## 1. Nói trong 1 phút

> Hệ thống nhận ảnh chụp, ảnh scan hoặc PDF của giấy tờ, đọc chữ tiếng Việt, tự nhận ra loại giấy tờ và điền các thông tin quan trọng vào biểu mẫu. Người dùng so với ảnh gốc, sửa chỗ sai rồi xuất ra JSON hoặc CSV. Hệ thống hỗ trợ văn bản hành chính, căn cước công dân và giấy khai sinh. Tất cả chạy trên máy cá nhân, không gửi giấy tờ ra ngoài.

## 2. Hệ thống chạy thế nào

```
Ảnh/PDF → Tiền xử lý → OCR → Phân loại → Trích xuất → Người dùng kiểm tra → JSON/CSV
```

| Bước | Làm gì | File |
|---|---|---|
| Tiền xử lý | Đọc ảnh/PDF, thu nhỏ ảnh lớn, xoay thẳng trang bị nghiêng | `app/preprocess.py` |
| OCR | RapidOCR tìm vị trí từng dòng chữ, VietOCR đọc chữ tiếng Việt trong dòng đó | `app/ocr.py` |
| Phân loại | Tìm từ khóa đặc trưng, cộng điểm, loại nào điểm cao nhất thì chọn. Điểm thấp thì ghi "Chưa xác định" | `app/classify.py` |
| Trích xuất | Dùng nhãn, vị trí dòng và biểu thức chính quy để lấy từng trường | `app/extract/` |
| Lưu và hiển thị | FastAPI, SQLite, HTML/CSS/JavaScript | `app/main.py`, `app/storage.py`, `app/static/` |

**Hai cách trích xuất cần nhớ**

- **Căn cước, khai sinh:** tìm nhãn như "Họ và tên", rồi lấy chữ ngay sau nhãn. Nếu không có thì nhìn sang bên phải, rồi xuống dòng dưới.
- **Văn bản hành chính:** dựa vào thể thức. Đầu trang có hai cột: bên trái là cơ quan và số, bên phải là quốc hiệu và ngày. Cuối trang bên trái là nơi nhận, bên phải là chức vụ và người ký.

Khoảng cách được tính theo chiều cao dòng chữ, không theo số pixel, nên ảnh to hay nhỏ đều dùng được.

## 3. Các bước demo

Chuẩn bị trước 10 phút: chạy `run.bat`, tải thử một ảnh để mô hình nạp sẵn vào bộ nhớ. Đóng bớt trình duyệt và phần mềm khác vì mô hình tốn RAM.

1. Mở `http://127.0.0.1:8000`, giới thiệu trang danh sách.
2. Tải lên `samples/citizen_id_01.png`. Trong lúc chờ, nói về các bước xử lý ở mục 2.
3. Bấm vào một ô thông tin, chỉ khung đánh dấu vị trí tương ứng trên ảnh.
4. Sửa một ô, bấm **Lưu**. Chỉ dòng "Máy đọc: ..." để thấy hệ thống giữ cả giá trị gốc.
5. Mở một văn bản hành chính đã xử lý sẵn, chỉ phần trích yếu và người ký.
6. Quay lại danh sách, tìm kiếm không dấu, rồi bấm **Xuất CSV**.

**Phòng khi trục trặc:** xử lý sẵn 3 giấy tờ từ trước. Nếu OCR chạy lâu thì mở các giấy tờ này để nói tiếp.

## 4. Kết quả đo

| | Bộ ảnh mẫu | Bộ bố cục khác |
|---|---:|---:|
| Số giấy tờ | 18 | 4 |
| Nhận đúng loại giấy tờ | 100% | 100% |
| Trường đúng hoàn toàn | 155/162 (95,7%) | 31/36 (86,1%) |
| F1 | 96,0% | 86,1% |
| CER (ký tự sai) | 0,8% | 3,0% |
| Thời gian mỗi giấy tờ | 14,1 giây | 15,6 giây |

Một trường chỉ được tính đúng khi khớp từng ký tự, kể cả dấu và chữ hoa. Phần lớn lỗi là sai dấu hoặc sai chữ hoa, ví dụ "Vũ Đức Thành" thành "Vũ Dức Thành".

**Phải nói rõ:** tất cả đều là ảnh tự tạo. Cả hai bộ đều đã được xem trong lúc sửa chương trình, nên đây không phải kết quả trên dữ liệu hoàn toàn mới. Bộ thứ hai chỉ có 4 ảnh, chưa đủ để kết luận chắc chắn.

Chi tiết ở `reports/evaluation.md` và `reports/evaluation_bo_cuc_khac.md`.

## 5. Câu hỏi hay gặp

**OCR là gì? Em có tự huấn luyện mô hình không?**
OCR là chuyển chữ trong ảnh thành văn bản. Em không tự huấn luyện mà dùng hai mô hình có sẵn. Phần xây dựng trong đề tài là quy trình xử lý, phân loại, trích xuất thông tin, ứng dụng web và bộ đánh giá.

**Vì sao dùng hai mô hình OCR?**
RapidOCR tìm vị trí dòng chữ tốt và nhẹ, còn VietOCR được huấn luyện cho tiếng Việt nên đọc dấu tốt hơn. Kết hợp lại thì mỗi mô hình làm việc nó giỏi.

**Vì sao dùng luật mà không dùng học sâu để trích xuất?**
Giấy tờ hành chính có thể thức khá cố định, và em không có tập dữ liệu gán nhãn đủ lớn. Luật thì dễ giải thích, dễ sửa, chạy được trên máy không có GPU. Nhược điểm là gặp mẫu quá khác thì phải bổ sung luật.

**Precision, recall, F1 là gì?**
Precision: trong các trường máy điền, bao nhiêu phần đúng. Recall: trong các trường cần có, máy lấy đúng được bao nhiêu phần. F1 là trung bình điều hòa của hai số đó. CER là tỷ lệ ký tự sai, càng thấp càng tốt.

**Độ tin cậy lấy từ đâu?**
Từ xác suất mà VietOCR trả về cho dòng chữ. Đây không phải xác suất trường đó đúng, nên người dùng vẫn cần kiểm tra. Ô trống hoặc dưới 0,8 được tô vàng.

**Ảnh nghiêng thì sao?**
Hệ thống thử xoay ở nhiều góc nhỏ và chọn góc làm các dòng chữ nằm ngang rõ nhất. Chỉ xử lý được nghiêng nhẹ, khoảng 8 độ trở lại. Ảnh xoay ngang 90 độ thì phải xoay trước.

**Bảo mật thế nào?**
OCR chạy trên máy, web chỉ nhận kết nối từ chính máy đó. Tuy vậy dữ liệu lưu chưa mã hóa và chưa có đăng nhập, nên hiện chỉ phù hợp cho một người dùng.

**Khó khăn gặp phải là gì?**
Hai ví dụ cụ thể. Một là khi cắt dòng chữ quá sát, VietOCR tự đọc thêm chữ ở đầu dòng, chẳng hạn "SỞ GIÁO DỤC" thành "TRONG SỞ GIÁO DỤC". Cách sửa là nới vùng cắt thêm khoảng 20% chiều cao dòng. Hai là nhãn và giá trị có khi cùng dòng, có khi khác dòng, nên phải thử lần lượt bên phải rồi bên dưới, và kiểm tra giá trị có hợp lệ không (tên không chứa chữ số, số căn cước đủ 12 số).

**Vì sao không dùng ảnh thật?**
Giấy tờ thật chứa thông tin cá nhân. Em dùng ảnh tự tạo, dữ liệu giả và đóng dấu "MẪU".

**Có dùng công cụ AI khi làm không?**
Trả lời đúng sự thật và theo quy định của môn. Quan trọng là giải thích được từng phần.

## 6. Hạn chế nên nói thẳng

- Mới đo trên ảnh tự tạo, chưa đo trên bản scan thật. Kết quả thực tế có thể thấp hơn.
- OCR còn nhầm dấu và chữ hoa, chữ thường.
- Chưa đọc chữ viết tay. Dấu mộc hoặc chữ ký đè lên chữ có thể gây sai.
- Chạy bằng CPU nên chậm, khoảng 15 giây một trang trên máy đã đo; máy đang bận có thể lâu hơn.

**Hướng phát triển:** thu thập ảnh thật đã được đồng ý và che thông tin, huấn luyện thêm VietOCR, bổ sung loại giấy tờ, thêm đăng nhập và mã hóa dữ liệu.

## 7. Cần đọc kỹ trước khi bảo vệ

Theo thứ tự: `app/pipeline.py` (ngắn nhất, thấy toàn bộ quy trình), `app/extract/base.py`, `app/extract/administrative.py`, `app/classify.py`. Tự thử tải lên từng loại giấy tờ và sửa một trường ít nhất một lần.
