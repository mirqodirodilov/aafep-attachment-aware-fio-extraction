AAFEP test PDF fayllari

Swagger endpoint:
POST /api/v1/extract-fio

Request type: multipart/form-data

Test 01 - Metadata match:
main_file: 01_metadata_declared_index/main_01_ilova16.pdf
attachments: 01_metadata_declared_index/namuna_without_number.pdf
attachment_indexes: 16
Kutiladi: source_type=REFERENCED_ATTACHMENT, match_method=METADATA, FIO=Karimov Jasur Abdullayevich

Test 02 - Filename match + Russian:
main_file: 02_filename_match_russian/main_02_prilozhenie9.pdf
attachments: 02_filename_match_russian/attachment_9.pdf
attachment_indexes: bo'sh qoldiring
Kutiladi: match_method=FILENAME, FIO=Каримов Жасур Абдуллаевич

Test 03 - Header match unknown filename:
main_file: 03_header_match_unknown_name/main_03_ilova25.pdf
attachments: 03_header_match_unknown_name/unknown_name.pdf
attachment_indexes: bo'sh qoldiring
Kutiladi: match_method=HEADER, FIO=Aliyev Sardor Akmalovich

Test 04 - Main only:
main_file: 04_main_only/main_04_main_has_fio.pdf
attachments: bo'sh
attachment_indexes: bo'sh
Kutiladi: source_type=MAIN_DOC, FIO=Nishonov Behruz Anvarovich

Test 05 - Fallback all attachments:
main_file: 05_fallback_all_attachments/main_05_no_reference_no_fio.pdf
attachments: 05_fallback_all_attachments/random_attachment.pdf
attachment_indexes: bo'sh
Kutiladi: source_type=ALL_ATTACHMENTS_SCAN, fallback_used=true, FIO=Usmonov Diyor Bekzodovich

Test 06 - Priority main vs attachment:
main_file: 06_priority_main_vs_attachment/main_06_priority.pdf
attachments: 06_priority_main_vs_attachment/ilova-16-priority.pdf
attachment_indexes: bo'sh yoki 16
Kutiladi: source_type=REFERENCED_ATTACHMENT, FIO=Karimov Jasur Abdullayevich

Test 07 - Multiple attachments:
main_file: 07_multiple_attachments/main_07_multiple.pdf
attachments: ilova-16.pdf, namuna.pdf, attachment_9.pdf
attachment_indexes: bo'sh
Kutiladi: source_type=REFERENCED_ATTACHMENT, FIO=Xasanov Shohruh Murodovich
