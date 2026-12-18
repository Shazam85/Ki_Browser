# {{tieu_de}}

{{#don_vi}}**Đơn vị:** {{don_vi}}
{{/don_vi}}{{#nguoi_lap}}**Người lập:** {{nguoi_lap}}
{{/nguoi_lap}}**Kỳ báo cáo:** {{ky_bao_cao}}
**Tuần:** {{tuan}}/{{nam}} (Thứ Hai {{tuan_tu}} – Chủ Nhật {{tuan_den}})
**Ngày lập:** {{ngay_lap}}

## I. Tổng quan

| Chỉ tiêu | Số lượng |
|---|---|
| File tạo mới | {{so_moi}} |
| File chỉnh sửa | {{so_sua}} |
| File đã xóa | {{so_xoa}} |
| Tổng file có hoạt động | {{tong}} |
| Tổng dung lượng file mới/sửa | {{tong_dung_luong}} |

## II. Hoạt động theo ngày

| Ngày | Thứ | Tuần | Tạo mới | Chỉnh sửa | Đã xóa |
|---|---|---|---|---|---|
{{#theo_ngay}}| {{ngay}} | {{thu}} | {{tuan}} | {{moi}} | {{sua}} | {{xoa}} |
{{/theo_ngay}}

## III. Theo loại file

| Loại file | Số file |
|---|---|
{{#theo_loai}}| {{loai}} | {{so}} |
{{/theo_loai}}

## IV. Theo thư mục

| Thư mục | Số file |
|---|---|
{{#theo_thu_muc}}| {{thu_muc}} | {{so}} |
{{/theo_thu_muc}}

## V. Chi tiết file tạo mới ({{so_moi}})

{{#ds_moi}}{{phieu}}
{{/ds_moi}}{{^ds_moi}}Không có file tạo mới trong kỳ.
{{/ds_moi}}

## VI. Chi tiết file chỉnh sửa ({{so_sua}})

{{#ds_sua}}{{phieu}}
{{/ds_sua}}{{^ds_sua}}Không có file chỉnh sửa trong kỳ.
{{/ds_sua}}

{{#co_xoa}}## VII. File đã xóa ({{so_xoa}})

{{#ds_xoa}}- {{duong_dan}} (phát hiện lúc {{thoi_gian}})
{{/ds_xoa}}
{{/co_xoa}}
## Nhận xét / Kế hoạch tiếp theo

- …

*Báo cáo được tạo tự động bởi KiScan lúc {{ngay_lap}}.*
