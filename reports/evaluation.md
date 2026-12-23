# Kết quả đánh giá trên ảnh mẫu

Số liệu dưới đây đến từ ảnh tổng hợp và không đại diện cho ảnh scan thật.

## Tổng quan (24 giấy tờ)

| Chỉ số | Giá trị |
|---|---:|
| Nhận đúng loại giấy tờ | 100,0% |
| Trường đúng hoàn toàn | 207/210 (98,6%) |
| F1 trên tất cả các trường | 98,8% |
| CER trên giá trị trường | 0,1% |
| WER trên giá trị trường | 0,4% |
| Thời gian mỗi giấy tờ | 37,2 giây |

## Trích xuất theo loại giấy tờ

| Loại | Đúng | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Văn bản hành chính | 52/54 | 96,3% | 96,3% | 96,3% |
| Căn cước công dân | 48/48 | 100,0% | 100,0% | 100,0% |
| Giấy khai sinh | 59/60 | 100,0% | 98,3% | 99,2% |
| Giấy phép lái xe | 48/48 | 100,0% | 100,0% | 100,0% |

## Trích xuất theo trường

| Trường | Đúng | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| document_type | 6/6 | 100,0% | 100,0% | 100,0% |
| issue_date | 12/12 | 100,0% | 100,0% | 100,0% |
| issuing_body | 5/6 | 83,3% | 83,3% | 83,3% |
| number_symbol | 6/6 | 100,0% | 100,0% | 100,0% |
| place | 6/6 | 100,0% | 100,0% | 100,0% |
| recipients | 5/6 | 83,3% | 83,3% | 83,3% |
| signer | 6/6 | 100,0% | 100,0% | 100,0% |
| signer_title | 6/6 | 100,0% | 100,0% | 100,0% |
| summary | 6/6 | 100,0% | 100,0% | 100,0% |
| date_of_birth | 18/18 | 100,0% | 100,0% | 100,0% |
| full_name | 18/18 | 100,0% | 100,0% | 100,0% |
| nationality | 18/18 | 100,0% | 100,0% | 100,0% |
| number | 17/18 | 100,0% | 94,4% | 97,1% |
| place_of_origin | 6/6 | 100,0% | 100,0% | 100,0% |
| place_of_residence | 12/12 | 100,0% | 100,0% | 100,0% |
| sex | 12/12 | 100,0% | 100,0% | 100,0% |
| valid_until | 12/12 | 100,0% | 100,0% | 100,0% |
| ethnicity | 6/6 | 100,0% | 100,0% | 100,0% |
| father_full_name | 6/6 | 100,0% | 100,0% | 100,0% |
| mother_full_name | 6/6 | 100,0% | 100,0% | 100,0% |
| place_of_birth | 6/6 | 100,0% | 100,0% | 100,0% |
| registration_date | 6/6 | 100,0% | 100,0% | 100,0% |
| license_class | 6/6 | 100,0% | 100,0% | 100,0% |

## Các trường sai

| Tệp | Trường | Đúng ra là | Máy đọc |
|---|---|---|---|
| administrative_01.png | issuing_body | SỞ GIÁO DỤC VÀ ĐÀO TẠO TỈNH AN BÌNH | SỞ GIÁO DỤC VÀ DÀO TẠO TỈNH AN BÌNH |
| administrative_01.png | recipients | Như trên; Lưu: VT, VP | như trên; Lưu: VT, VP |
| birth_certificate_01.png | number | KS-241/2020 |  |
