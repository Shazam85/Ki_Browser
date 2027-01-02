# KiiScan — Quản lý hồ sơ, văn bản, báo cáo lãnh đạo & kế hoạch tuần (chạy OFFLINE trên Windows)

KiiScan là công cụ văn phòng chạy hoàn toàn trên máy, gọn nhẹ, không cần Internet, phục vụ
**lãnh đạo, văn phòng và bộ phận tiếp nhận – giải quyết thủ tục hành chính**: cấp phép doanh nghiệp đa lĩnh vực,
đầu tư, Trung tâm tài chính quốc tế…

> **Mới — KiiScan 4 (bản Rust, khuyên dùng):** 1 file `KiiScan.exe` ~8 MB (tải về 3,8 MB), RAM khi mở giao diện
> ~22 MB (bản Python ~51 MB), không cần cài đặt, dùng chung dữ liệu với bản 3.x.
> Tải: <https://github.com/shazam85/ki_browser/releases/download/kiiscan-v4.0.0/KiiScan-Rust-Windows-x64.zip>
> — hướng dẫn: [`rust/README.md`](rust/README.md).

**Bản Python 3.x (Windows):** trang <https://github.com/shazam85/ki_browser/releases/tag/kiiscan-v3.0.0>

| File | Dùng khi |
|---|---|
| [`KiiScan-Windows-x64.zip`](https://github.com/shazam85/ki_browser/releases/download/kiiscan-v3.0.0/KiiScan-Windows-x64.zip) | Máy **không cần cài Python**: giải nén rồi chạy `KiiScan\KiiScan.exe` |
| [`KiiScan-Python-portable.zip`](https://github.com/shazam85/ki_browser/releases/download/kiiscan-v3.0.0/KiiScan-Python-portable.zip) | Máy đã có Python 3.10+ (bản rất nhẹ): giải nén rồi chạy `CAI_DAT_WINDOWS.bat` |

**Chức năng chính**

| Nhóm | Chức năng |
|---|---|
| **Tổng quan điều hành** (cho lãnh đạo) | Bảng số liệu: hồ sơ đang giải quyết, **quá hạn**, đến hạn hôm nay / sắp đến hạn, chờ bổ sung, đã giải quyết, **tỷ lệ đúng hạn**, giấy phép sắp hết hiệu lực, file mới hôm nay. Danh sách *việc cần chỉ đạo*, kết quả theo lĩnh vực. Một nút **Lập báo cáo lãnh đạo** ra Excel/Word/PDF. |
| **Hồ sơ cấp phép** | Tiếp nhận → thẩm định → chờ bổ sung → trình ký → cấp phép / từ chối. **Hạn xử lý tự tính theo ngày làm việc** (trừ Thứ Bảy, Chủ Nhật, lễ, **Tết âm lịch tự tính**, nghỉ bù). Thời gian chờ doanh nghiệp bổ sung không tính vào hạn. Cảnh báo quá hạn / sắp đến hạn, giấy phép sắp hết hiệu lực. **Nhập danh sách từ Excel/CSV** sẵn có, xuất Excel/Word/PDF, **nhật ký thay đổi từng hồ sơ** (truy vết). |
| **Văn bản hành chính** | Tự nhận diện trong file Word/PDF/Excel: **số, ký hiệu, loại văn bản, ngày ban hành, cơ quan ban hành, trích yếu, độ mật, độ khẩn, mã số doanh nghiệp, hạn nêu trong văn bản, số tiền/vốn** và **lĩnh vực** (đầu tư, doanh nghiệp, TTTC quốc tế, ngân hàng, chứng khoán, tài sản số, đất đai, xây dựng, môi trường…). Tự lập **Sổ văn bản** và danh sách **văn bản MẬT / KHẨN**. |
| **Quét file** | Theo dõi thư mục / ổ đĩa: file **mới, đã sửa, đã xóa** (chỉ Word, Excel, PDF, hình ảnh — tùy chọn). Đọc và **tóm tắt nội dung theo mẫu (form)**; AI Claude tùy chọn. |
| **Báo cáo công việc** | Theo ngày, tuần, tháng, giai đoạn; **tự chọn cột**, đổi tên cột, bật/tắt mục; xuất **Excel, Word, PDF** (và HTML, CSV…). Đặt tên file theo mẫu. |
| **Kế hoạch tuần** | Lặp kế hoạch sang tuần sau, ghi **số tuần ISO, thứ, ngày tháng năm**, chuyển tiếp việc chưa xong. |
| **Tự động & an toàn** | Lịch tự động (Task Scheduler): báo cáo ngày, báo cáo lãnh đạo tuần, **sao lưu dữ liệu** hằng ngày. Sao lưu / khôi phục 1 chạm. |
| **Giao diện** | 8 bảng màu (Sáng, Tối, Tương phản cao…), tự chọn màu, cỡ chữ. |

> Danh mục thủ tục và thời hạn đi kèm chỉ là **gợi ý ban đầu** (ví dụ đăng ký doanh nghiệp 3 ngày làm việc,
> cấp GCN đăng ký đầu tư 15 ngày, giấy phép xây dựng 20 ngày). Cơ quan cần đối chiếu văn bản quy phạm hiện hành
> (nhất là các thủ tục của Trung tâm tài chính quốc tế) và sửa trong **Hồ sơ cấp phép → ⚙ Danh mục & ngày nghỉ**.

---

## 1. Cài đặt trên PC Windows

1. Cài **Python 3.10 trở lên** từ <https://www.python.org/downloads/>.
   Khi cài, tick **"Add python.exe to PATH"** và giữ mục **"tcl/tk and IDLE"**.
2. Chép cả thư mục `KiiScan` vào máy, ví dụ `D:\KiiScan`.
3. Nháy đúp **`CAI_DAT_WINDOWS.bat`**. File này kiểm tra Python, cài thư viện tùy chọn
   (nếu máy có mạng) và tạo lối tắt **KiiScan** trên Desktop.
4. Mở chương trình bằng lối tắt **KiiScan** hoặc **`CHAY_KIISCAN.bat`**.

**Cách nhanh nhất:** tải `KiiScan-Windows-x64.zip` ở trên, giải nén (vd `D:\KiiScan`), chạy `KiiScan.exe`.
Không cần cài đặt, không cần Python, không cần Internet. Dữ liệu nằm trong `KiiScan\data`.

**Tự đóng gói .exe:** chạy `DONG_GOI_EXE.bat` một lần trên máy có Python và mạng
(dùng `build_exe.py`, đã loại các thư viện thừa cho bản nhẹ). Kết quả: `dist\KiiScan\KiiScan.exe`
và `dist\KiiScan-Windows-x64.zip`.

**Nâng cấp từ KiScan cũ:** chép bản mới vào cùng thư mục; dữ liệu `data\kiscan.db` được tự đổi tên thành
`kiiscan.db`, cấu hình và mẫu cũ được giữ (mẫu báo cáo cũ lưu thành `mau_bao_cao.v2.md`).

**Thư viện tùy chọn** (`requirements-optional.txt`):

| Thư viện | Dùng để |
|---|---|
| `fpdf2` | xuất báo cáo PDF (thiếu thì dùng Word hoặc LibreOffice có sẵn trên máy để đổi Word → PDF) |
| `pypdf` | đọc nội dung và số trang file PDF |
| `Pillow` | thông tin ảnh: kích thước, ngày chụp, thiết bị (thiếu thì chỉ đọc được kích thước) |
| `anthropic` | tóm tắt văn bản và mô tả ảnh bằng AI Claude |

Thiếu các thư viện này, chương trình vẫn chạy. Excel và Word luôn xuất được vì dùng Python chuẩn.

Dữ liệu được lưu trong thư mục `data\` cạnh chương trình, nên có thể chép cả thư mục sang USB để mang đi:

```
data\config.json        cấu hình
data\kiiscan.db         CSDL: hồ sơ cấp phép, nhật ký hồ sơ, snapshot file, lịch sử thay đổi
data\reports\           báo cáo (xlsx / docx / pdf / html / md / csv / txt)
data\plans\             kế hoạch tuần (xlsx / docx / pdf / html / md) + plans\json\2026-W52.json
data\templates\         MẪU báo cáo & mẫu tóm tắt (sửa thoải mái)
data\kiiscan.log        nhật ký
data\backup\            bản sao lưu KiiScan_SaoLuu_yyyymmdd_hhmmss.zip
```

Muốn để dữ liệu ở chỗ khác thì đặt biến môi trường `KIISCAN_DATA=D:\DuLieuKiiScan`.

---

## 2. Sử dụng (giao diện)

| Tab | Chức năng |
|---|---|
| **Tổng quan** | Số liệu điều hành, danh sách việc cần chỉ đạo (nháy đúp để mở hồ sơ), kết quả theo lĩnh vực. Bấm vào ô *Quá hạn*, *Sắp đến hạn*… để xem ngay danh sách. Chọn kỳ rồi bấm **LẬP BÁO CÁO LÃNH ĐẠO**. Nút **Sao lưu dữ liệu**. Dòng đỏ “⚠ N hồ sơ quá hạn” luôn hiện ở góc trên. |
| **Hồ sơ cấp phép** | **+ TIẾP NHẬN HỒ SƠ**: chọn thủ tục → tự điền lĩnh vực, thời hạn và **tính hạn xử lý**. *Chuyển trạng thái* (chọn nhiều hồ sơ cùng lúc), *Lịch sử*, *Mở thư mục HS*. Lọc theo tình trạng, lĩnh vực, cán bộ, tìm theo tên / mã số DN / số giấy phép. *Nhập Excel/CSV*, *Xuất danh sách* (Excel/Word/PDF). *⚙ Danh mục & ngày nghỉ*: thủ tục & thời hạn, cán bộ, ngưỡng cảnh báo, ngày nghỉ / làm bù theo thông báo, sao lưu & khôi phục. |
| **Thư mục & Quét** | Thêm thư mục hoặc cả ổ đĩa (C:\, D:\…). Bấm **QUÉT NGAY** bất cứ lúc nào. Xem lịch sử quét và danh sách file *Mới / Đã sửa / Đã xóa*; nháy đúp để mở file. Tick nhóm file cần quét: **Word, Excel, PDF, Hình ảnh**; ô *Đuôi bổ sung* để thêm loại khác (vd `.pptx`). Có thể bật so sánh nội dung (hash). |
| **Báo cáo** | Chọn kỳ: *Hôm nay, Hôm qua, Tuần này, Tuần trước, Tháng này, Tháng trước* hoặc *Tùy chọn từ ngày → đến ngày*. Tick định dạng **Excel / Word / PDF** (và HTML, Markdown, CSV, TXT nếu cần). Nút **⚙ Chọn cột & mục báo cáo…** mở hộp chọn cột (xem mục 4). Bấm **LẬP BÁO CÁO**. |
| **Kế hoạch tuần** | Xem, thêm, sửa và tick hoàn thành công việc theo từng thứ và ngày. Bấm **LẶP KẾ HOẠCH SANG TUẦN SAU** để tạo tuần kế tiếp (xem mục 5). |
| **Lịch trình** | Hẹn giờ tự động: quét, quét + báo cáo, lập kế hoạch tuần sau. Mỗi lịch chạy theo giờ và thứ, hoặc mỗi N phút. Có nút **Cài vào Windows Task Scheduler** để lịch chạy cả khi chưa mở KiiScan. |
| **Cài đặt & Mẫu** | Tiêu đề, người lập, đơn vị, mẫu đặt tên file, thư mục bỏ qua, số câu tóm tắt, chọn bộ tóm tắt *offline / claude*, phông chữ PDF, định dạng kế hoạch, việc định kỳ hằng tuần, nút mở mẫu để sửa. |
| **Giao diện & màu** | Chọn bảng màu, bấm **Chọn…** cạnh từng màu (nền, chữ, nút nổi bật, tiêu đề bảng, dòng chọn…) để tự chỉnh, **Mặc định** để trả lại. Đổi cỡ chữ. Màu nổi bật cũng là màu tiêu đề bảng trong Excel/PDF nếu bạn chọn trong hộp chọn cột. |

> **Lưu ý:** lần quét **đầu tiên** của mỗi thư mục chỉ **lập mốc**, tức là ghi lại hiện trạng.
> Từ lần quét sau, chương trình mới báo file mới, đã sửa hoặc đã xóa. Báo cáo theo ngày hay giai đoạn
> dựa vào **ngày tạo / ngày sửa của file**, nên lập báo cáo ngay sau lần quét đầu vẫn đúng.

---

## 3. Hồ sơ cấp phép, văn bản hành chính & báo cáo lãnh đạo

### Tính hạn theo ngày làm việc

- Hạn = ngày làm việc thứ N **kể từ ngày sau ngày tiếp nhận**; bỏ qua Thứ Bảy, Chủ Nhật và ngày nghỉ lễ
  theo Bộ luật Lao động 2019: 1/1, **Tết Âm lịch 5 ngày (tự tính theo âm lịch mọi năm)**, Giỗ Tổ 10/3 âm lịch,
  30/4, 1/5, 2/9 + 1 ngày liền kề; ngày lễ trùng cuối tuần được **nghỉ bù**.
- Ngày nghỉ thêm hoặc ngày làm bù theo thông báo hằng năm của Chính phủ: nhập trong *⚙ Danh mục & ngày nghỉ*.
- Khi chuyển hồ sơ sang **Chờ bổ sung**, đồng hồ dừng; khi tiếp tục, hạn được cộng thêm số ngày làm việc đã chờ
  (ghi chú tự động “Gia hạn N ngày LV do chờ bổ sung”).
- Tình trạng: *Trong hạn*, *Sắp đến hạn* (≤ 2 ngày LV, chỉnh được), *Đến hạn hôm nay*, *Quá hạn N ngày LV*;
  với hồ sơ đã xong: *Trước hạn*, *Đúng hạn*, *Quá hạn*.

### Nhập danh sách hồ sơ có sẵn từ Excel / CSV

Dùng file đang theo dõi ở bộ phận một cửa, không cần sửa mẫu. Chương trình tự tìm dòng tiêu đề (trong 10 dòng đầu)
và nhận các cột như: *Mã/Số hồ sơ, Tên doanh nghiệp / tổ chức, Mã số thuế, Lĩnh vực, Tên thủ tục, Kênh tiếp nhận,
Ngày tiếp nhận, Thời hạn, Hạn giải quyết / Ngày hẹn trả, Tình trạng, Cán bộ thụ lý, Ngày trả kết quả, Số GCN,
Hiệu lực đến, Ghi chú* (có dấu hay không dấu đều được). Nhập lại cùng file thì **cập nhật** theo mã hồ sơ.

### Báo cáo lãnh đạo (Excel / Word / PDF)

Bố cục số liệu theo kiểu báo cáo tình hình, kết quả giải quyết thủ tục hành chính:

| Số hồ sơ nhận giải quyết | Đã giải quyết | Đang giải quyết |
|---|---|---|
| Kỳ trước chuyển qua · Mới tiếp nhận · trong đó trực tuyến | Trước hạn · Đúng hạn · Quá hạn | Còn trong hạn · Đã quá hạn |

kèm **tỷ lệ đúng hạn**, bảng theo **lĩnh vực** và theo **cán bộ**, danh sách **cảnh báo** (quá hạn, đến hạn,
chờ bổ sung, giấy phép sắp hết hiệu lực), giấy phép đã cấp trong kỳ, thống kê **văn bản** trong kỳ
(theo lĩnh vực, văn bản MẬT/KHẨN, sổ văn bản) và mục **Đề xuất, kiến nghị**.
File Excel có các sheet: *Tổng hợp, Theo lĩnh vực, Theo cán bộ, Cảnh báo, GP sắp hết hạn, Danh sách hồ sơ, Sổ văn bản*.

### Văn bản hành chính trong báo cáo công việc

Trong **Báo cáo → ⚙ Chọn cột & mục báo cáo** có thêm các cột: *Số / ký hiệu, Ngày ban hành, Loại văn bản,
Cơ quan ban hành, Trích yếu, Độ mật, Độ khẩn, Lĩnh vực, Mã số DN / MST, Hạn nêu trong VB, Số tiền / vốn*,
và các mục *Thống kê theo lĩnh vực, Sổ văn bản, Văn bản MẬT / KHẨN*. Cách nhận diện theo thể thức của
Nghị định 30/2020/NĐ-CP về công tác văn thư (vd `Số: 1234/QĐ-UBND`, “ngày 15 tháng 3 năm 2026”, “V/v …”).
Bộ từ khóa phân loại lĩnh vực sửa được trong `data\config.json` (khóa `linh_vuc`).

> Văn bản dạng **ảnh scan** (PDF không có lớp chữ) cần OCR trước thì mới đọc được nội dung.

---

## 4. Báo cáo theo mẫu (form) & đặt tên

### Chọn cột & mục báo cáo (không cần sửa mẫu)

Tab **2. Báo cáo** → **⚙ Chọn cột & mục báo cáo…**:

- Danh sách bên trái là các cột có thể dùng: STT, Trạng thái (Mới/Đã sửa), Tên file, Loại file, Đuôi,
  Dung lượng, Thời gian, Thứ, Tuần, Ngày tạo, Ngày sửa, Thư mục, Đường dẫn, Tóm tắt, Từ khóa, Số từ,
  Số trang/sheet, Kích thước ảnh, Ngày chụp, Thiết bị chụp, Tác giả, Tiêu đề tài liệu, Số lần sửa, Ghi chú.
- **Thêm →** / **← Bỏ** / **▲ ▼** để chọn và sắp xếp cột. Nháy đúp một cột để **đổi tên** (vd "Tên file" → "Tài liệu").
- Tick các **mục** muốn có: Tổng quan, Theo ngày, Theo loại file, Theo thư mục, Bảng chi tiết,
  Phiếu tóm tắt từng file, File đã xóa, Nhận xét.
- **Sắp xếp** dòng theo cột nào, tăng/giảm; **hướng giấy PDF** (tự động / dọc / ngang); **màu tiêu đề bảng**.

Cột đã chọn được dùng cho Excel (sheet *Chi tiết*, có lọc và cố định dòng tiêu đề), Word, PDF, CSV và HTML.
File Excel còn có các sheet *Tổng quan, Theo ngày, Theo loại file, Theo thư mục, Đã xóa*.

### Mẫu báo cáo: `data\templates\mau_bao_cao.md`

Cách viết mẫu:

- `{{bien}}` để chèn một giá trị.
- `{{#danh_sach}} … {{/danh_sach}}` để lặp qua một danh sách.
- `{{^danh_sach}} … {{/danh_sach}}` cho nội dung hiện ra khi danh sách rỗng.

Biến của báo cáo:

| Nhóm | Biến |
|---|---|
| Thông tin chung | `tieu_de`, `ky_bao_cao`, `tu_ngay`, `den_ngay`, `ngay_lap`, `nguoi_lap`, `don_vi` |
| Tuần | `tuan`, `nam`, `tuan_tu`, `tuan_den` |
| Số liệu | `so_moi`, `so_sua`, `so_xoa`, `tong`, `tong_dung_luong` |

Danh sách:

| Danh sách | Các trường |
|---|---|
| `theo_ngay` | `ngay`, `thu`, `tuan`, `moi`, `sua`, `xoa` |
| `theo_loai` | `loai`, `so` |
| `theo_thu_muc` | `thu_muc`, `so` |
| `ds_moi`, `ds_sua` | từng file, dùng các biến của phiếu tóm tắt bên dưới |
| `ds_xoa` | `duong_dan`, `thoi_gian` |

Báo cáo HTML, Word và TXT đều được tạo từ cùng mẫu này. Sửa mẫu một lần là mọi định dạng đổi theo.

### Mẫu tóm tắt từng file: `data\templates\mau_tom_tat.txt`

Biến: `stt`, `ten_file`, `duong_dan`, `thu_muc`, `loai_file`, `trang_thai`, `kich_thuoc`,
`thoi_gian`, `thu`, `tuan`, `ngay_tao`, `ngay_sua`, `tom_tat`, `tu_khoa`, `so_tu`, `so_lan_sua`, `ghi_chu`.

### Mẫu tên file (trong Cài đặt)

Mẫu mặc định: `BaoCao_{kieu}_{nam}-W{tuan:02d}_{tu}_den_{den}`
→ ví dụ `BaoCao_Ngay_2026-W51_20261218_den_20261218.docx`

| Biến | Ý nghĩa |
|---|---|
| `{kieu}` | Ngay / Tuan / Thang / GiaiDoan |
| `{nam}` | năm |
| `{tuan:02d}` | số tuần, 2 chữ số |
| `{thang}`, `{ngay}` | tháng, ngày |
| `{tu}`, `{den}` | ngày bắt đầu và kết thúc, dạng yyyymmdd |
| `{gio}` | giờ lập (HHMM) |
| `{lap_luc}` | thời điểm lập |

### Loại file được quét & đọc

| Nhóm | Đuôi file | Thông tin đọc được |
|---|---|---|
| Word | .doc .docx .docm .dot .dotx .dotm | nội dung, tóm tắt, số trang, tác giả, tiêu đề |
| Excel | .xls .xlsx .xlsm .xlsb .xltx .xltm .csv | nội dung ô, tóm tắt, số sheet, tác giả |
| PDF | .pdf | nội dung, tóm tắt, số trang (cần `pypdf`); PDF dạng ảnh scan sẽ được ghi chú "cần OCR" |
| Hình ảnh | .jpg .jpeg .png .gif .bmp .tif .tiff .webp .heic .heif .svg .ico .jfif | kích thước, số MP, ngày chụp, thiết bị (cần `Pillow`); bật Claude để có mô tả nội dung ảnh |

File khác (txt, exe, zip…) bị bỏ qua. Muốn quét thêm thì gõ đuôi vào ô *Đuôi bổ sung*.
File `.doc` và `.xls` đời cũ chỉ đọc được gần đúng.

### Bộ tóm tắt

- **offline** (mặc định): chọn ra những câu quan trọng nhất và các từ khóa, có hỗ trợ từ ghép
  tiếng Việt như "báo cáo", "dự án".
- **claude**: dùng AI Claude để tóm tắt hay hơn. Cách bật:
  1. Cài thư viện: `pip install anthropic` (bản .exe đã có sẵn).
  2. Đăng nhập: `ant auth login   # hoặc đặt ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart`.
     Cũng có thể điền API key vào tab Cài đặt.
  3. Máy phải có Internet khi tóm tắt.

  Mặc định dùng model `claude-opus-5-5`. Nếu mất mạng hoặc gặp lỗi, chương trình tự chuyển về bộ offline.
  Mỗi file chỉ gửi tối đa `max_chars` ký tự (mặc định 200.000), và Claude được báo khi tài liệu bị cắt bớt.

---

## 5. Kế hoạch tuần & lặp kế hoạch

Khi bấm **LẶP KẾ HOẠCH SANG TUẦN SAU** (hoặc khi lịch `weekly_plan` chạy), chương trình làm như sau:

1. Tạo tuần kế tiếp theo chuẩn ISO, ví dụ **Tuần 52/2026: Thứ Hai 21/12/2026 → Chủ Nhật 27/12/2026**.
   Chương trình xử lý đúng năm có 53 tuần và tuần vắt sang năm mới.
2. Thêm các **việc định kỳ**: theo từng thứ, theo T2–T6, hoặc cho cả tuần.
3. **Chuyển tiếp** các việc chưa xong của tuần này, kèm ghi chú "Chuyển tiếp từ Tuần 51/2026".
   Nếu tick *"Lặp lại cả việc đã xong"*, những việc đã xong cũng được chép sang.
4. Ghi **Tổng kết tuần trước**: tỉ lệ việc hoàn thành, số file tạo mới / sửa / xóa và các file tiêu biểu.
5. Xuất kế hoạch ra `KeHoach_2026-W52_20261221_den_20261227.md / .html / .docx`.

---

## 6. Lịch trình tự động

Có sẵn 5 lịch mẫu, sửa được trong tab *Lịch trình*:

| Lịch | Chạy lúc | Công việc |
|---|---|---|
| `BaoCaoNgay` | T2–T6, 17:30 | quét + báo cáo ngày |
| `KeHoachTuanSau` | T6, 16:30 | quét + báo cáo tuần + lập kế hoạch tuần sau |
| `QuetDinhKy` | mỗi 60 phút (đang tắt) | quét thay đổi |
| `BaoCaoLanhDaoTuan` | T6, 16:00 (đang tắt) | báo cáo lãnh đạo tuần (hồ sơ, cảnh báo, văn bản) |
| `SaoLuuDuLieu` | T2–T6, 12:00 (đang tắt) | sao lưu dữ liệu ra `data\backup` (giữ 30 bản gần nhất) |

Các loại công việc khác có thể chọn: *Kiểm tra hồ sơ quá hạn / sắp đến hạn* (ghi vào nhật ký).

Có hai cách cho lịch chạy:

- **Trong ứng dụng:** tick *BẬT lịch tự động*, rồi để KiiScan mở. Chạy `TU_DONG_CHAY_KHI_KHOI_DONG.bat`
  để KiiScan tự mở mỗi khi đăng nhập Windows. Lịch nào lỡ giờ trong ngày sẽ được chạy bù.
- **Windows Task Scheduler:** bấm *Cài vào Task Scheduler*. Lịch vẫn chạy khi chưa mở ứng dụng.
  Các lịch được đặt trong thư mục `\KiiScan` của Task Scheduler.

---

## 7. Dòng lệnh (tùy chọn)

```bat
python kiiscan_app.py                         :: mở giao diện
python kiiscan_app.py add-folder "D:\TaiLieu"
python kiiscan_app.py scan --list             :: quét ngay, in file mới/đổi/xóa
python kiiscan_app.py report --period day     :: day|yesterday|week|last_week|month|last_month|range
python kiiscan_app.py report --period range --from 01/12/2026 --to 18/12/2026 --format docx,html,csv
python kiiscan_app.py plan --show             :: lặp kế hoạch sang tuần sau
python kiiscan_app.py plan --repeat-all
python kiiscan_app.py week                    :: hôm nay là tuần mấy
python kiiscan_app.py run-job BaoCaoNgay      :: chạy 1 lịch
python kiiscan_app.py schedule run|install|uninstall|list

:: Hồ sơ cấp phép & báo cáo lãnh đạo
python kiiscan_app.py hoso import "D:\So theo doi ho so.xlsx"
python kiiscan_app.py hoso add --doanh-nghiep "Công ty A" --thu-tuc "Cấp giấy phép xây dựng" --can-bo "Lan"
python kiiscan_app.py hoso list | canh-bao | history | export --format xlsx,pdf
python kiiscan_app.py lanhdao --period month --format xlsx,docx,pdf
python kiiscan_app.py lanhdao --period range --from 01/01/2026 --to 31/12/2026
python kiiscan_app.py ngay-nghi --nam 2027                  :: xem lễ, Tết, nghỉ bù
python kiiscan_app.py ngay-nghi --tu 12/02/2026 --so-ngay 15 :: tính hạn theo ngày làm việc
python kiiscan_app.py backup                                :: sao lưu; backup --restore file.zip để khôi phục
```

`hoso canh-bao` trả mã thoát 2 khi có hồ sơ quá hạn (dùng được trong script giám sát).

Chương trình cũng chạy trên Linux và macOS. Ở đó, dùng `schedule list` để xem các dòng cron gợi ý.

## 8. Kiểm thử

```bash
python -m unittest discover -s tests          # kiểm thử đơn vị
python tests/windows_e2e.py --gui --tasks     # đầu-cuối: dòng lệnh, giao diện, Task Scheduler
python tests/windows_e2e.py --exe dist\KiiScan\KiiScan.exe   # chạy thử bản .exe
```

Kết quả, báo cáo mẫu và ảnh chụp giao diện nằm trong thư mục `e2e_out\`.

Trên GitHub, workflow **KiiScan Windows** (`.github/workflows/kiiscan-windows.yml`) tự chạy mọi kiểm thử trên
máy Windows thật mỗi khi `KiiScan/` thay đổi: unit test (Python 3.10 và 3.13), đầu-cuối (dòng lệnh, giao diện,
Task Scheduler), đóng gói `KiiScan.exe` và chạy thử bản .exe. Chỉ khi tất cả đạt, bản phát hành ở trang
Releases mới được cập nhật. Ảnh chụp giao diện và báo cáo mẫu ở mục **Artifacts** của lượt chạy.
