# {{tieu_de}}

{{#don_vi}}**Đơn vị:** {{don_vi}}
{{/don_vi}}{{#nguoi_lap}}**Người lập:** {{nguoi_lap}}
{{/nguoi_lap}}**Kỳ báo cáo:** {{ky_bao_cao}}
**Tuần:** {{tuan}}/{{nam}} (Thứ Hai {{tuan_tu}} – Chủ Nhật {{tuan_den}})
**Ngày lập:** {{ngay_lap}}

{{#hien_tong_quan}}## {{so_tong_quan}}. Tổng quan

| Chỉ tiêu | Số lượng |
|---|---|
| File tạo mới | {{so_moi}} |
| File chỉnh sửa | {{so_sua}} |
| File đã xóa | {{so_xoa}} |
| Tổng file có hoạt động | {{tong}} |
| Tổng dung lượng file mới/sửa | {{tong_dung_luong}} |

{{/hien_tong_quan}}{{#hien_theo_ngay}}## {{so_theo_ngay}}. Hoạt động theo ngày

| Ngày | Thứ | Tuần | Tạo mới | Chỉnh sửa | Đã xóa |
|---|---|---|---|---|---|
{{#theo_ngay}}| {{ngay}} | {{thu}} | {{tuan}} | {{moi}} | {{sua}} | {{xoa}} |
{{/theo_ngay}}

{{/hien_theo_ngay}}{{#hien_theo_loai}}## {{so_theo_loai}}. Theo loại file

| Loại file | Số file |
|---|---|
{{#theo_loai}}| {{loai}} | {{so}} |
{{/theo_loai}}

{{/hien_theo_loai}}{{#hien_theo_thu_muc}}## {{so_theo_thu_muc}}. Theo thư mục

| Thư mục | Số file |
|---|---|
{{#theo_thu_muc}}| {{thu_muc}} | {{so}} |
{{/theo_thu_muc}}

{{/hien_theo_thu_muc}}{{#hien_theo_linh_vuc}}## {{so_theo_linh_vuc}}. Theo lĩnh vực

| Lĩnh vực | Số file |
|---|---|
{{#theo_linh_vuc}}| {{linh_vuc}} | {{so}} |
{{/theo_linh_vuc}}{{^theo_linh_vuc}}| (chưa phân loại được) | 0 |
{{/theo_linh_vuc}}

{{/hien_theo_linh_vuc}}{{#hien_bang_chi_tiet}}## {{so_bang_chi_tiet}}. Bảng chi tiết file ({{so_moi}} mới, {{so_sua}} sửa)

{{bang_chi_tiet}}

{{/hien_bang_chi_tiet}}{{#hien_so_van_ban}}## {{so_so_van_ban}}. Sổ văn bản ({{so_vb}} văn bản nhận diện được)

{{bang_so_van_ban}}

{{/hien_so_van_ban}}{{#hien_vb_mat_khan}}## {{so_vb_mat_khan}}. Văn bản MẬT / KHẨN cần lưu ý ({{so_mat_khan}})

{{bang_mat_khan}}

{{/hien_vb_mat_khan}}{{#hien_phieu_tom_tat}}## {{so_phieu_tom_tat}}. Phiếu tóm tắt từng file

### File tạo mới ({{so_moi}})

{{#ds_moi}}{{phieu}}
{{/ds_moi}}{{^ds_moi}}Không có file tạo mới trong kỳ.
{{/ds_moi}}

### File chỉnh sửa ({{so_sua}})

{{#ds_sua}}{{phieu}}
{{/ds_sua}}{{^ds_sua}}Không có file chỉnh sửa trong kỳ.
{{/ds_sua}}

{{/hien_phieu_tom_tat}}{{#hien_ds_xoa}}## {{so_ds_xoa}}. File đã xóa ({{so_xoa}})

{{#ds_xoa}}- {{duong_dan}} (phát hiện lúc {{thoi_gian}})
{{/ds_xoa}}

{{/hien_ds_xoa}}{{#hien_nhan_xet}}## {{so_nhan_xet}}. Nhận xét / Kế hoạch tiếp theo

- …

{{/hien_nhan_xet}}*Báo cáo được tạo tự động bởi KiiScan lúc {{ngay_lap}}.*
