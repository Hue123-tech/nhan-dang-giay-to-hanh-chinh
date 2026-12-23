# Ảnh bố cục khác

Số liệu dưới đây đến từ ảnh tổng hợp và không đại diện cho ảnh scan thật.

## Tổng quan (4 giấy tờ)

| Chỉ số | Giá trị |
|---|---:|
| Nhận đúng loại giấy tờ | 100,0% |
| Trường đúng hoàn toàn | 31/36 (86,1%) |
| F1 trên tất cả các trường | 86,1% |
| CER trên giá trị trường | 3,0% |
| WER trên giá trị trường | 6,9% |
| Thời gian mỗi giấy tờ | 15,6 giây |

## Trích xuất theo loại giấy tờ

| Loại | Đúng | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Văn bản hành chính | 15/18 | 83,3% | 83,3% | 83,3% |
| Căn cước công dân | 8/8 | 100,0% | 100,0% | 100,0% |
| Giấy khai sinh | 8/10 | 80,0% | 80,0% | 80,0% |

## Trích xuất theo trường

| Trường | Đúng | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| document_type | 2/2 | 100,0% | 100,0% | 100,0% |
| issue_date | 2/2 | 100,0% | 100,0% | 100,0% |
| issuing_body | 2/2 | 100,0% | 100,0% | 100,0% |
| number_symbol | 2/2 | 100,0% | 100,0% | 100,0% |
| place | 1/2 | 50,0% | 50,0% | 50,0% |
| recipients | 1/2 | 50,0% | 50,0% | 50,0% |
| signer | 2/2 | 100,0% | 100,0% | 100,0% |
| signer_title | 1/2 | 50,0% | 50,0% | 50,0% |
| summary | 2/2 | 100,0% | 100,0% | 100,0% |
| date_of_birth | 2/2 | 100,0% | 100,0% | 100,0% |
| full_name | 1/2 | 50,0% | 50,0% | 50,0% |
| nationality | 2/2 | 100,0% | 100,0% | 100,0% |
| number | 2/2 | 100,0% | 100,0% | 100,0% |
| place_of_origin | 1/1 | 100,0% | 100,0% | 100,0% |
| place_of_residence | 1/1 | 100,0% | 100,0% | 100,0% |
| sex | 2/2 | 100,0% | 100,0% | 100,0% |
| valid_until | 1/1 | 100,0% | 100,0% | 100,0% |
| ethnicity | 1/1 | 100,0% | 100,0% | 100,0% |
| father_full_name | 1/1 | 100,0% | 100,0% | 100,0% |
| mother_full_name | 0/1 | 0,0% | 0,0% | 0,0% |
| place_of_birth | 1/1 | 100,0% | 100,0% | 100,0% |
| registration_date | 1/1 | 100,0% | 100,0% | 100,0% |

## Các trường sai

| Tệp | Trường | Đúng ra là | Máy đọc |
|---|---|---|---|
| letter.png | signer_title | TL. CỤC TRƯỞNG TRƯỞNG PHÒNG KẾ HOẠCH | TL. CỤC TRƯỞNG TRƯỞNG PHÒNG KÊ HOẠCH |
| decision.png | place | Đồi Thông | Đổi Thông |
| decision.png | recipients | Như Điều 1; Lưu: VT | Như điều 1; Lưu: VT |
| birth.png | full_name | PHAN TUỆ LÂM | phan tuệ lâm |
| birth.png | mother_full_name | LƯƠNG THỊ HÀ | Lương THị Hà |
