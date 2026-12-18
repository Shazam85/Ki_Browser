# KiScan — Trợ lý quét file, tóm tắt, báo cáo & kế hoạch tuần (chạy OFFLINE)

KiScan theo dõi các thư mục / ổ đĩa bạn chọn. Nó nhận ra **file mới, file đã sửa, file đã xóa**,
đọc và **tóm tắt nội dung theo mẫu (form)** của bạn, rồi lập **báo cáo công việc** cho một ngày,
một tuần, một tháng hoặc một giai đoạn bạn chọn. Nó cũng **lặp kế hoạch sang tuần sau**,
có ghi **số tuần (chuẩn ISO), thứ, ngày tháng năm** đầy đủ.

Chương trình chạy hoàn toàn trên máy, không cần Internet. AI Claude chỉ dùng khi bạn bật trong Cài đặt.

---

## 1. Cài đặt trên PC Windows

1. Cài **Python 3.10 trở lên** từ <https://www.python.org/downloads/>.
   Khi cài, tick **"Add python.exe to PATH"** và giữ mục **"tcl/tk and IDLE"**.
2. Chép cả thư mục `file_scanner` vào máy, ví dụ `D:\KiScan`.
3. Nháy đúp **`CAI_DAT_WINDOWS.bat`**. File này kiểm tra Python, cài thư viện tùy chọn
   (nếu máy có mạng) và tạo lối tắt **KiScan** trên Desktop.
4. Mở chương trình bằng lối tắt **KiScan** hoặc **`CHAY_KISCAN.bat`**.

**Dùng trên máy không cài Python:** chạy `DONG_GOI_EXE.bat` một lần trên máy có Python và mạng.
Sau đó chép thư mục `dist\KiScan` sang máy kia và chạy `KiScan.exe`.

**Thư viện tùy chọn** (`requirements-optional.txt`):

| Thư viện | Dùng để |
|---|---|
| `pypdf` | đọc và tóm tắt file PDF |
| `anthropic` | tóm tắt bằng AI Claude |

Thiếu hai thư viện này, chương trình vẫn chạy bình thường. Chỉ PDF là không đọc được nội dung,
và phần tóm tắt dùng bộ offline.

Dữ liệu được lưu trong thư mục `data\` cạnh chương trình, nên có thể chép cả thư mục sang USB để mang đi:

```
data\config.json        cấu hình
data\kiscan.db          CSDL snapshot file + lịch sử thay đổi
data\reports\           báo cáo (md / html / docx / csv / txt)
data\plans\             kế hoạch tuần (md / html / docx) + plans\json\2026-W52.json
data\templates\         MẪU báo cáo & mẫu tóm tắt (sửa thoải mái)
data\kiscan.log         nhật ký
```

Muốn để dữ liệu ở chỗ khác thì đặt biến môi trường `KISCAN_DATA=D:\DuLieuKiScan`.

---

## 2. Sử dụng (giao diện)

| Tab | Chức năng |
|---|---|
| **1. Thư mục & Quét** | Thêm thư mục hoặc cả ổ đĩa (C:\, D:\…). Bấm **QUÉT NGAY** bất cứ lúc nào. Xem lịch sử quét và danh sách file *Mới / Đã sửa / Đã xóa*; nháy đúp để mở file. Có thể chỉ quét một số đuôi file (`.docx .xlsx .pdf`) và bật so sánh nội dung (hash). |
| **2. Báo cáo** | Chọn kỳ: *Hôm nay, Hôm qua, Tuần này, Tuần trước, Tháng này, Tháng trước* hoặc *Tùy chọn từ ngày → đến ngày*. Chọn định dạng **MD / HTML / DOCX (Word) / CSV (Excel) / TXT** rồi bấm **LẬP BÁO CÁO**. |
| **3. Kế hoạch tuần** | Xem, thêm, sửa và tick hoàn thành công việc theo từng thứ và ngày. Bấm **LẶP KẾ HOẠCH SANG TUẦN SAU** để tạo tuần kế tiếp (xem mục 4). |
| **4. Lịch trình** | Hẹn giờ tự động: quét, quét + báo cáo, lập kế hoạch tuần sau. Mỗi lịch chạy theo giờ và thứ, hoặc mỗi N phút. Có nút **Cài vào Windows Task Scheduler** để lịch chạy cả khi chưa mở KiScan. |
| **5. Cài đặt & Mẫu** | Tiêu đề, người lập, đơn vị, mẫu đặt tên file, thư mục bỏ qua, số câu tóm tắt, chọn bộ tóm tắt *offline / claude*, việc định kỳ hằng tuần, nút mở mẫu để sửa. |

> **Lưu ý:** lần quét **đầu tiên** của mỗi thư mục chỉ **lập mốc**, tức là ghi lại hiện trạng.
> Từ lần quét sau, chương trình mới báo file mới, đã sửa hoặc đã xóa. Báo cáo theo ngày hay giai đoạn
> dựa vào **ngày tạo / ngày sửa của file**, nên lập báo cáo ngay sau lần quét đầu vẫn đúng.

---

## 3. Báo cáo theo mẫu (form) & đặt tên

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

### Đọc nội dung file

Chương trình đọc được các loại file sau mà không cần thư viện ngoài:

- Word `.docx`, Excel `.xlsx`, PowerPoint `.pptx`
- OpenOffice `.odt`, `.ods`, `.odp`
- `.txt`, `.md`, `.csv`, `.rtf`, `.html`, `.eml`, mã nguồn

PDF cần thư viện `pypdf`. File `.doc` và `.xls` đời cũ chỉ đọc được gần đúng.

### Bộ tóm tắt

- **offline** (mặc định): chọn ra những câu quan trọng nhất và các từ khóa, có hỗ trợ từ ghép
  tiếng Việt như "báo cáo", "dự án".
- **claude**: dùng AI Claude để tóm tắt hay hơn. Cách bật:
  1. Cài thư viện: `pip install anthropic`.
  2. Lấy API key trong Claude Console, điền vào Cài đặt hoặc đặt biến môi trường `ANTHROPIC_API_KEY`.
  3. Máy phải có Internet khi tóm tắt.

  Mặc định dùng model `claude-opus-5-5`. Nếu mất mạng hoặc gặp lỗi, chương trình tự chuyển về bộ offline.
  Mỗi file chỉ gửi tối đa `max_chars` ký tự (mặc định 200.000), và Claude được báo khi tài liệu bị cắt bớt.

---

## 4. Kế hoạch tuần & lặp kế hoạch

Khi bấm **LẶP KẾ HOẠCH SANG TUẦN SAU** (hoặc khi lịch `weekly_plan` chạy), chương trình làm như sau:

1. Tạo tuần kế tiếp theo chuẩn ISO, ví dụ **Tuần 52/2026: Thứ Hai 21/12/2026 → Chủ Nhật 27/12/2026**.
   Chương trình xử lý đúng năm có 53 tuần và tuần vắt sang năm mới.
2. Thêm các **việc định kỳ**: theo từng thứ, theo T2–T6, hoặc cho cả tuần.
3. **Chuyển tiếp** các việc chưa xong của tuần này, kèm ghi chú "Chuyển tiếp từ Tuần 51/2026".
   Nếu tick *"Lặp lại cả việc đã xong"*, những việc đã xong cũng được chép sang.
4. Ghi **Tổng kết tuần trước**: tỉ lệ việc hoàn thành, số file tạo mới / sửa / xóa và các file tiêu biểu.
5. Xuất kế hoạch ra `KeHoach_2026-W52_20261221_den_20261227.md / .html / .docx`.

---

## 5. Lịch trình tự động

Có sẵn 3 lịch mẫu, sửa được trong tab *Lịch trình*:

| Lịch | Chạy lúc | Công việc |
|---|---|---|
| `BaoCaoNgay` | T2–T6, 17:30 | quét + báo cáo ngày |
| `KeHoachTuanSau` | T6, 16:30 | quét + báo cáo tuần + lập kế hoạch tuần sau |
| `QuetDinhKy` | mỗi 60 phút (đang tắt) | quét thay đổi |

Có hai cách cho lịch chạy:

- **Trong ứng dụng:** tick *BẬT lịch tự động*, rồi để KiScan mở. Chạy `TU_DONG_CHAY_KHI_KHOI_DONG.bat`
  để KiScan tự mở mỗi khi đăng nhập Windows. Lịch nào lỡ giờ trong ngày sẽ được chạy bù.
- **Windows Task Scheduler:** bấm *Cài vào Task Scheduler*. Lịch vẫn chạy khi chưa mở ứng dụng.
  Các lịch được đặt trong thư mục `\KiScan` của Task Scheduler.

---

## 6. Dòng lệnh (tùy chọn)

```bat
python kiscan_app.py                         :: mở giao diện
python kiscan_app.py add-folder "D:\TaiLieu"
python kiscan_app.py scan --list             :: quét ngay, in file mới/đổi/xóa
python kiscan_app.py report --period day     :: day|yesterday|week|last_week|month|last_month|range
python kiscan_app.py report --period range --from 01/12/2026 --to 18/12/2026 --format docx,html,csv
python kiscan_app.py plan --show             :: lặp kế hoạch sang tuần sau
python kiscan_app.py plan --repeat-all
python kiscan_app.py week                    :: hôm nay là tuần mấy
python kiscan_app.py run-job BaoCaoNgay      :: chạy 1 lịch
python kiscan_app.py schedule run|install|uninstall|list
```

Chương trình cũng chạy trên Linux và macOS. Ở đó, dùng `schedule list` để xem các dòng cron gợi ý.

## 7. Kiểm thử

```bash
python -m unittest discover -s tests
```
