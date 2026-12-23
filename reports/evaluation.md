# Kết quả đánh giá trên ảnh mẫu

Số liệu dưới đây đến từ ảnh tổng hợp và không đại diện cho ảnh scan thật.

## Tổng quan (18 giấy tờ)

| Chỉ số | Giá trị |
|---|---:|
| Nhận đúng loại giấy tờ | 100,0% |
| Trường đúng hoàn toàn | 155/162 (95,7%) |
| F1 trên tất cả các trường | 96,0% |
| CER trên giá trị trường | 0,8% |
| WER trên giá trị trường | 1,3% |
| Thời gian mỗi giấy tờ | 14,1 giây |

## Trích xuất theo loại giấy tờ

| Loại | Đúng | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Văn bản hành chính | 51/54 | 94,4% | 94,4% | 94,4% |
| Căn cước công dân | 45/48 | 93,8% | 93,8% | 93,8% |
| Giấy khai sinh | 59/60 | 100,0% | 98,3% | 99,2% |

## Trích xuất theo trường

| Trường | Đúng | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| document_type | 6/6 | 100,0% | 100,0% | 100,0% |
| issue_date | 6/6 | 100,0% | 100,0% | 100,0% |
| issuing_body | 5/6 | 83,3% | 83,3% | 83,3% |
| number_symbol | 5/6 | 83,3% | 83,3% | 83,3% |
| place | 6/6 | 100,0% | 100,0% | 100,0% |
| recipients | 5/6 | 83,3% | 83,3% | 83,3% |
| signer | 6/6 | 100,0% | 100,0% | 100,0% |
| signer_title | 6/6 | 100,0% | 100,0% | 100,0% |
| summary | 6/6 | 100,0% | 100,0% | 100,0% |
| date_of_birth | 12/12 | 100,0% | 100,0% | 100,0% |
| full_name | 11/12 | 91,7% | 91,7% | 91,7% |
| nationality | 12/12 | 100,0% | 100,0% | 100,0% |
| number | 11/12 | 100,0% | 91,7% | 95,7% |
| place_of_origin | 4/6 | 66,7% | 66,7% | 66,7% |
| place_of_residence | 6/6 | 100,0% | 100,0% | 100,0% |
| sex | 12/12 | 100,0% | 100,0% | 100,0% |
| valid_until | 6/6 | 100,0% | 100,0% | 100,0% |
| ethnicity | 6/6 | 100,0% | 100,0% | 100,0% |
| father_full_name | 6/6 | 100,0% | 100,0% | 100,0% |
| mother_full_name | 6/6 | 100,0% | 100,0% | 100,0% |
| place_of_birth | 6/6 | 100,0% | 100,0% | 100,0% |
| registration_date | 6/6 | 100,0% | 100,0% | 100,0% |

## Các trường sai

| Tệp | Trường | Đúng ra là | Máy đọc |
|---|---|---|---|
| administrative_01.png | issuing_body | SỞ GIÁO DỤC VÀ ĐÀO TẠO TỈNH AN BÌNH | SỞ GIÁO DỤC VÀ DÀO TẠO TỈNH AN BÌNH |
| administrative_03.png | number_symbol | 127/SGDĐT-GDTrH | 127/SGDĐT-GDTih |
| administrative_03.png | recipients | Như trên; Lưu: VT, VP | như trên; Lưu: VT, VP |
| citizen_id_01.png | place_of_origin | Xã Bình An, tỉnh An Bình | ofongm Xã Bình An, tỉnh An Bình |
| citizen_id_02.png | place_of_origin | Xã Bình An, tỉnh Minh Hải | ofongm Xã Bình An, tỉnh Minh Hải |
| citizen_id_06.png | full_name | Vũ Đức Thành | Vũ Dức Thành |
| birth_certificate_01.png | number | KS-241/2020 |  |
