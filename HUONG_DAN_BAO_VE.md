# Hướng dẫn bảo vệ bài tập lớn

**Đề tài:** Xây dựng hệ thống nhận dạng và trích xuất thông tin từ giấy tờ hành chính

## 1. Nói trong 1 phút

> Hệ thống nhận ảnh chụp, ảnh scan hoặc PDF của giấy tờ, đọc chữ tiếng Việt, tự nhận ra loại giấy tờ và điền các thông tin quan trọng vào biểu mẫu. Người dùng so với ảnh gốc, sửa chỗ sai rồi xuất ra JSON hoặc CSV. Hệ thống hỗ trợ căn cước công dân, giấy phép lái xe, giấy khai sinh và văn bản hành chính. Tất cả chạy trên máy cá nhân, không gửi giấy tờ ra ngoài.

## 2. Hệ thống chạy thế nào

```
Ảnh/PDF → Tiền xử lý → OCR → Phân loại → Khớp khuôn thẻ → Trích xuất → Đối chiếu QR → Người dùng kiểm tra → JSON/CSV
```

| Bước | Làm gì | File |
|---|---|---|
| Tiền xử lý | Đọc ảnh/PDF, thu nhỏ ảnh lớn, xoay thẳng trang bị nghiêng | `app/preprocess.py` |
| OCR | RapidOCR tìm vị trí từng dòng chữ, VietOCR đọc chữ tiếng Việt trong dòng đó | `app/ocr.py` |
| Phân loại | Tìm từ khóa đặc trưng, cộng điểm, loại nào điểm cao nhất thì chọn. Điểm thấp thì ghi "Chưa xác định" | `app/classify.py` |
| Khớp khuôn thẻ | Dùng chữ in sẵn trên căn cước, bằng lái làm mốc để cắt và nắn thẳng tấm thẻ | `app/card.py` |
| Đối chiếu QR | Đọc mã QR trên căn cước gắn chip để sửa chỗ OCR đọc sai | `app/qr.py` |
| Trích xuất | Dùng nhãn, vị trí dòng và biểu thức chính quy để lấy từng trường | `app/extract/` |
| Lưu và hiển thị | FastAPI, SQLite, HTML/CSS/JavaScript | `app/main.py`, `app/storage.py`, `app/static/` |

**Hai cách trích xuất cần nhớ**

- **Căn cước, bằng lái, khai sinh:** tìm nhãn như "Họ và tên", rồi lấy chữ ngay sau nhãn. Nếu không có thì nhìn sang bên phải, rồi xuống dòng dưới.
- **Văn bản hành chính:** dựa vào thể thức. Đầu trang có hai cột: bên trái là cơ quan và số, bên phải là quốc hiệu và ngày. Cuối trang bên trái là nơi nhận, bên phải là chức vụ và người ký.

Khoảng cách được tính theo chiều cao dòng chữ, không theo số pixel, nên ảnh to hay nhỏ đều dùng được.

## 3. Các bước demo

Chuẩn bị trước 10 phút: chạy `run.bat`, tải thử một ảnh để mô hình nạp sẵn vào bộ nhớ. Đóng bớt trình duyệt và phần mềm khác vì mô hình tốn RAM.

1. Mở `http://127.0.0.1:8000`, giới thiệu trang danh sách.
2. Tải lên `samples/citizen_id_01.png` (thẻ chụp nghiêng trên bàn, máy sẽ tự cắt và nắn thẳng). Trong lúc chờ, nói về các bước xử lý ở mục 2.
3. Bấm vào một ô thông tin, chỉ khung đánh dấu vị trí tương ứng trên ảnh.
4. Sửa một ô, bấm **Lưu**. Chỉ dòng "Máy đọc: ..." để thấy hệ thống giữ cả giá trị gốc.
5. Mở một văn bản hành chính đã xử lý sẵn, chỉ phần trích yếu và người ký.
6. Quay lại danh sách, tìm kiếm không dấu, rồi bấm **Xuất CSV**.

**Phòng khi trục trặc:** xử lý sẵn 3 giấy tờ từ trước. Nếu OCR chạy lâu thì mở các giấy tờ này để nói tiếp.

## 4. Kết quả đo

| | Bộ ảnh mẫu | Bộ bố cục khác |
|---|---:|---:|
| Số giấy tờ | 24 | 4 |
| Nhận đúng loại giấy tờ | 100% | 100% |
| Trường đúng hoàn toàn | 207/210 (98,6%) | 33/36 (91,7%) |
| F1 | 98,8% | 91,7% |
| CER (ký tự sai) | 0,1% | 1,9% |
| Thời gian mỗi giấy tờ | 37,2 giây | 38,2 giây |

Một trường chỉ được tính đúng khi khớp từng ký tự, kể cả dấu và chữ hoa. Phần lớn lỗi là sai dấu hoặc sai chữ hoa, ví dụ "ĐÀO TẠO" thành "DÀO TẠO".

**Thử trên thẻ thật (5 ảnh chụp: 4 căn cước, 1 giấy phép lái xe):** đúng 39/40 trường (không xét dấu phẩy và chữ hoa, chữ thường), nhận đúng loại cả 5 ảnh. Ba trong bốn ảnh căn cước đọc được mã QR nên số, họ tên, ngày sinh, giới tính và nơi thường trú được lấy theo QR. Lỗi còn lại là mất dấu trong tên ở ảnh bị lóa, không đọc được QR. Ảnh thật có thông tin cá nhân nên không đưa vào mã nguồn.

**Thử thêm 5 ảnh khác (2 căn cước, 1 giấy phép lái xe, 1 giấy khai sinh mẫu cũ, 1 nghị định):** lần đầu có 4 ảnh bị sai hoặc thiếu thông tin, trong đó nghị định bị nhận nhầm thành căn cước vì "Căn cứ" gần giống "Căn cước". Sau khi sửa, nhận đúng loại cả 5 ảnh và đúng 38/40 trường (cũng không xét chữ hoa, chữ thường). Hai lỗi còn lại là một chữ số trong ngày hết hạn và một dấu trong quê quán. Căn cước hết hạn đúng ngày sinh nhật, nên khi hai ngày lệch nhau chương trình đánh dấu để người dùng kiểm tra.

**Phải nói rõ:** hai bộ trong bảng là ảnh tự tạo, còn 10 ảnh thật là quá ít để kết luận. Tất cả các ảnh, kể cả ảnh thật, đều đã được xem trong lúc sửa chương trình, nên đây không phải kết quả trên dữ liệu hoàn toàn mới. Bộ thứ hai chỉ có 4 ảnh, chưa đủ để kết luận chắc chắn.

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
Hệ thống thử xoay ở nhiều góc nhỏ và chọn góc làm các dòng chữ nằm ngang rõ nhất. Sau đó dựa vào hướng của các dòng chữ để xoay ảnh chụp nghiêng nhiều, nằm ngang hoặc lộn ngược.

**Bảo mật thế nào?**
OCR chạy trên máy, web chỉ nhận kết nối từ chính máy đó. Tuy vậy dữ liệu lưu chưa mã hóa và chưa có đăng nhập, nên hiện chỉ phù hợp cho một người dùng.

**Khó khăn gặp phải là gì?**
Hai ví dụ cụ thể. Một là khi cắt dòng chữ quá sát, VietOCR tự đọc thêm chữ ở đầu dòng, chẳng hạn "SỞ GIÁO DỤC" thành "TRONG SỞ GIÁO DỤC". Cách sửa là nới vùng cắt thêm khoảng 20% chiều cao dòng. Hai là nhãn và giá trị có khi cùng dòng, có khi khác dòng, nên phải thử lần lượt bên phải rồi bên dưới, và kiểm tra giá trị có hợp lệ không (tên không chứa chữ số, số căn cước đủ 12 số).

**Thẻ thật khác ảnh tự tạo ở điểm nào?**
Nền hoa văn làm bước tìm dòng bỏ sót chữ nhạt, nên phải hạ ngưỡng từ 0,5 xuống 0,4. Dấu "/" in nghiêng hay bị đọc thành "I", "1" hoặc "7", nên phải bỏ nhãn tiếng Anh theo cách linh hoạt hơn. Dòng bị nghiêng thì được xoay thẳng riêng trước khi đọc.

**Khớp khuôn thẻ hoạt động thế nào?**
Mọi căn cước gắn chip đều cùng kích thước 85,6 x 54 mm và chữ in sẵn luôn ở cùng một chỗ. Chương trình tìm các dòng in sẵn như "CĂN CƯỚC CÔNG DÂN", "Quê quán", ghép với vị trí đã biết trên khuôn, rồi dùng RANSAC tính phép biến đổi affine đưa ảnh về khuôn. RANSAC giúp bỏ qua vài mốc bị sai. Nếu không đủ 5 mốc khớp hoặc thẻ bị méo quá thì giữ nguyên ảnh ban đầu.

**Có mã QR rồi thì cần gì OCR?**
QR chỉ có trên căn cước gắn chip, không có quê quán, quốc tịch và ngày hết hạn. Ảnh mờ hoặc lóa thì không đọc được QR. Bằng lái và các giấy tờ khác vẫn phải đọc bằng OCR. QR còn dùng để đối chiếu: số trong QR khác số in trên thẻ thì báo cần kiểm tra.

**Đã có dự án nào tương tự chưa? Khác gì?**
Có. `ntvuongg/vnese-id-extractor-v2` đọc căn cước gắn chip và có dùng YOLO để dò vùng thông tin. `kaylode/vietnamese-ocr-toolbox` tìm vùng chữ bằng PAN rồi đọc bằng VietOCR. Đề tài này cũng dùng VietOCR (`pbcquoc/vietocr`, của tác giả người Việt), nhưng lấy thông tin bằng nhãn và vị trí thay vì huấn luyện bộ dò riêng, hỗ trợ bốn loại giấy tờ và có bước để người dùng kiểm tra, sửa.

**Vì sao không huấn luyện lại mô hình?**
Cần rất nhiều ảnh có đáp án và máy có GPU. Vài ảnh thật chỉ đủ để tìm lỗi và kiểm tra. Nếu huấn luyện trên vài ảnh, mô hình dễ học thuộc các ảnh đó.

**Vì sao không đưa ảnh thật vào bộ dữ liệu?**
Giấy tờ thật chứa thông tin cá nhân. Em dùng ảnh tự tạo, dữ liệu giả và đóng dấu "MẪU".

**Có dùng công cụ AI khi làm không?**
Trả lời đúng sự thật và theo quy định của môn. Quan trọng là giải thích được từng phần.

## 6. Hạn chế nên nói thẳng

- Chủ yếu đo trên ảnh tự tạo, mới thử 5 ảnh thẻ thật. Kết quả thực tế có thể thấp hơn.
- OCR còn nhầm dấu và chữ hoa, chữ thường.
- Khuôn thẻ mới có cho căn cước gắn chip và giấy phép lái xe nhựa. Mẫu thẻ "Căn cước" mới từ 2024 chưa được thử.
- Ảnh bị lóa đèn có thể mất chữ. Chưa đọc mặt sau thẻ và chữ viết tay. Dấu mộc hoặc chữ ký đè lên chữ có thể gây sai.
- Chạy bằng CPU nên chậm, khoảng 20 đến 40 giây một trang trên máy đã đo, tùy máy đang rảnh hay bận.

**Hướng phát triển:** thu thập ảnh thật đã được đồng ý và che thông tin, huấn luyện thêm VietOCR, bổ sung loại giấy tờ, thêm đăng nhập và mã hóa dữ liệu.

## 7. Cần đọc kỹ trước khi bảo vệ

Theo thứ tự: `app/pipeline.py` (ngắn nhất, thấy toàn bộ quy trình), `app/card.py`, `app/extract/base.py`, `app/extract/administrative.py`, `app/classify.py`. Tự thử tải lên từng loại giấy tờ và sửa một trường ít nhất một lần.
